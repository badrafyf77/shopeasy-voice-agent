"""Code side of Gemini Live's fast tools (ARCHITECTURE §2). Phase 5 declares them to ADK.

Live only decides *when* to call them; every decision is made here: the identity state machine,
which proposals exist, what gets executed, when a ticket is created. Results are small dicts with a
`status` that Sara's instruction maps to what she says.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import AsyncIterator
from typing import get_args

from dspy import LMError

from shopeasy.core.gate import OutputGate, for_live
from shopeasy.core.gateway import ShopGateway, ShopToolError
from shopeasy.core.identity import normalize_phone, on_confirmation, on_phone
from shopeasy.core.limits import (
    Limits,
    brain_budget_left,
    charge_brain_calls,
    on_injection_attempt,
    on_unresolved,
    with_progress_and_timeout,
)
from shopeasy.core.state import CallState, CallStore, Language, ProposalRef
from shopeasy.observability.events import Observer, span
from shopeasy.observability.trace import retrieved
from shopeasy.shop.rules import HANDOFF_REASONS

log = logging.getLogger(__name__)


# Only explicit final refusals qualify for this shortcut. Questions, conditional language
# and requests with additional clauses continue through normal intent handling.
_CANCELLATION_WITHDRAWAL = re.compile(
    r"(?:no[, ]+)?(?:please )?(?:don.t cancel (?:it|(?:my |the )?order)|"
    r"(?:i.ve|i have|i) changed my mind[.!; ]+keep (?:it|(?:my |the )?order))"
    r"|(?:non[, ]+)?(?:finalement[, ]+)?ne l.annulez pas"
    r"|(?:صافي[، ]+)?(?:ما تلغيهاش|ما تلغيوهاش|ما تلغيش الكوموند|ما بقيتش باغي نلغيها)"
)
_DARIJA_REVERSED_CANCELLATION = re.compile(
    r"بغيت نلغي(?:ها| الكوموند)?[.، ]+ولكن (?:أنا )?(?:صافي )?(?:صراحة )?"
    r"(?:ما بقيتش باغي(?:[.، ]+بدلت رأيي)?|بدلت رأيي)$"
)

_CANCELLATION_REFERENCE = re.compile(r"cancel|annul|لغي|لغاء", re.IGNORECASE)
_CANCELLATION_INFORMATION = re.compile(
    r"(?:i (?:want|would like) to know (?:if|whether)|what happens if) i (?:can )?cancel\b"
    r"|je (?:veux|voudrais) savoir si je peux annuler\b"
    r"|بغيت نعرف واش ممكن نلغي",
    re.IGNORECASE,
)

_EXPLICIT_CALLBACK_REQUEST = re.compile(
    r"please (?:have someone )?call me back|i (?:want|need) (?:a callback|someone to call me back)"
    r"|je (?:veux|voudrais) (?:un rappel|qu.on me rappelle)|rappelez-moi s.il vous plaît"
    r"|بغيت شي حد يعيط ليا",
    re.IGNORECASE,
)

_DELIVERY_PROBLEM = re.compile(
    r"delivery (?:is )?(?:late|delayed)|(?:hasn.t|has not|never) arrived"
    r"|livraison en retard|(?:مازال|ما زال) ما وصل|تأخر|تعطل",
    re.IGNORECASE,
)

_CALLBACK_DECLINE = re.compile(
    r"(?:no[,. ]+)?(?:thanks[,. ]+)?(?:i (?:do not|don.t) want a callback|please don.t call me back)"
    r"|no(?:[ ,]+thank(?:s| you))?"
    r"|non(?:[ ,]+merci)?|ne me rappelez pas"
    r"|لا(?:[، ]+شكرا)?|ما تعيطوش ليا"
)


def _declines_callback(text: str) -> bool:
    return _CALLBACK_DECLINE.fullmatch(text.strip().casefold().rstrip(".! ")) is not None


def _withdraws_cancellation(text: str) -> bool:
    text = text.strip().casefold().rstrip(".! ")
    return bool(_CANCELLATION_WITHDRAWAL.fullmatch(text) or _DARIJA_REVERSED_CANCELLATION.search(text))


class CallTools:
    def __init__(
        self,
        state: CallState,
        store: CallStore,
        gateway: ShopGateway,
        limits: Limits,
        observer: Observer | None = None,
        *,
        brain=None,  # ShopBrain (Phase 3); optional so identity/action tools work without it
        gate: OutputGate | None = None,
        refunds=None,  # RefundWorkflow
        summarizer=None,  # TicketSummarizer: the staff note, written after the call
    ):
        self.state, self.store, self.gateway, self.limits, self.observer = (
            state,
            store,
            gateway,
            limits,
            observer,
        )
        self.brain, self.gate, self.refunds, self.summarizer = brain, gate, refunds, summarizer
        self._callback: str | None = None
        self._callback_offered_at: int | None = None
        self._deferred_shop_request: str | None = None
        self._ticket_lock = asyncio.Lock()
        self._reason: str | None = None  # the ticket's reason code
        self._trace_turn = 0  # transcript turns exclude CLI's implicit identity confirmation
        self._lookup: dict = {}
        self._doing = "idle"
        self._provider_fallback_started = False
        # customer turns seen (typed or transcribed): a confirm needs one after the question (decision 0004)
        self._turns, self._turn_seen = 0, asyncio.Event()
        self._last_customer_words = ""
        self._named_at = 0
        self._verified_at: int | None = None
        self._identity_prompt_at = 0
        self._lookup_task: asyncio.Task | None = None
        self._lookup_input: tuple[int, str] | None = None
        self._lookup_superseded = False
        self._lookup_idle = asyncio.Event()
        self._lookup_idle.set()
        self._asking, self._asked_at = False, -1  # one ask_brain per customer turn (real calls, 2026-12-08)
        self._reported_turn = 0
        self.greeting_cut = False  # the caller talked over the greeting: they never heard it is recorded
        self.waiting = False  # suppress speech while the lookup runs
        self._offered_at: dict[str, int] = {}
        self._withdrawn_proposals: set[str] = set()
        self._uncertain_returns: set[str] = set()
        self.said: list[str] = []  # "customer: …" / "sara: …", read by the brain before any action
        self._offers: dict[str, tuple[str, int]] = {}  # proposal → (what was offered, len(said) then)
        self.last_brain = None  # the last brain Prediction and gate flags (agent-brain panel, evals)
        self.last_flags: tuple = ()
        self.exchanges: list[dict] = []  # what the shop was asked and answered: input of the staff summary
        self.case_file: dict | None = (
            None  # the verified customer's orders, read once (change A); None: unread
        )
        self.ticket_summary: str | None = None

    @property
    def trace_turn(self) -> int:
        return self._trace_turn

    def _emit(self, kind: str, data: dict, security: bool = False) -> None:
        if kind == "transcript" and data.get("role") == "customer":
            self._trace_turn += 1
        if self._lookup and kind in {
            "lookup_started",
            "lookup_attempt",
            "lookup_cancelled",
            "lookup_finished",
            "ask_brain_progress",
            "brain_step",
            "case_file",
            "gate_flag",
            "brain_turn",
        }:
            data = data | self._lookup
        if self.observer:
            self.observer.emit(self.state.call_id, kind, data, security=security)

    def _done(
        self,
        tool: str,
        started: float,
        out: dict,
        security: bool = False,
        *,
        executed_proposal: str | None = None,
    ) -> dict:
        event = {"tool": tool, "ms": round((time.perf_counter() - started) * 1000), **out}
        if tool == "ask_brain" and out.get("status") != "already_asked":
            event.update(self._lookup)
        if executed_proposal:
            event["proposal_id"] = executed_proposal
        self._emit("tool_call", event, security)
        return out

    # --- the customer's answer comes before any confirm ------------------------------------------

    def note_customer_turn(self, text: str = "") -> None:
        """The customer said something (typed text, or a finished input transcription)."""
        self._last_customer_words = text
        if self._callback_offered_at is not None and _declines_callback(text):
            self._callback_offered_at = None
        if text:
            self.said.append(f"customer: {text}")
        if _withdraws_cancellation(text):
            cancellations = [ref for ref in self.state.open_proposals.values() if ref.type == "cancellation"]
            if len(cancellations) == 1:
                ref = cancellations[0]
                self._remove_proposal(ref.proposal_id)
                self._withdrawn_proposals.add(ref.proposal_id)
                self._emit("proposal_withdrawn", {"proposal_id": ref.proposal_id, "action": ref.type})
        self._turns += 1
        self._turn_seen.set()
        self._turn_seen = asyncio.Event()

    def note_sara(self, text: str) -> None:
        self.said.append(f"sara: {text}")

    async def _answered_since(self, mark: int) -> bool:
        """True once a customer turn came after `mark`. On audio, Live may call the tool before the
        transcription of the "yes" arrives (ADK: tool_call can precede input_transcription), so wait a little."""
        if self._turns > mark:
            return True
        try:
            await asyncio.wait_for(self._turn_seen.wait(), self.limits.answer_wait_s)
        except TimeoutError:
            return False
        return self._turns > mark

    # --- identity ---------------------------------------------------------------------------------

    async def verify_customer(self, phone: str) -> dict:
        """Live heard the caller's phone number."""
        started = time.perf_counter()
        with span("tool:verify_customer", call_id=self.state.call_id):
            found, normalized = None, normalize_phone(phone)
            if normalized and self.state.identity.status in ("anonymous", "awaiting_confirmation"):
                try:
                    found = await self.gateway.find_customer(self.state.call_id, normalized)
                except Exception as e:  # MCP/HTTP failure: no identity decision on missing data
                    log.warning("identity lookup failed: %s", e)
                    return self._done("verify_customer", started, {"status": "technical_problem"})
            self.state.identity, out = on_phone(
                self.state.identity, phone, found, self.limits.identity_failures_handoff
            )
            if out["status"] == "handoff":
                out |= await self._ticket("identity_failed")
            if out["status"] == "confirm_name":
                self._named_at = self._turns
                self._identity_prompt_at = len(self.said)
            return self._done(
                "verify_customer", started, out, security=out["status"] in ("not_found", "handoff")
            )

    async def confirm_identity(self, confirmed: bool) -> dict:
        """The caller said whether the first name Sara read back is theirs."""
        started = time.perf_counter()
        if self.state.identity.status == "awaiting_confirmation" and not await self._answered_since(
            self._named_at
        ):
            # Sara confirmed before the caller answered: nothing changes, no failure counted
            return self._done("confirm_identity", started, {"status": "wait_for_answer"}, security=True)
        self.state.identity, out = on_confirmation(
            self.state.identity, confirmed, self.limits.identity_failures_handoff
        )
        if out["status"] == "verified":
            self._verified_at = self._turns
            await self.store.save(self.state)
            if self._explicit_delivery_callback():
                ticket = await self._ticket("delivery_problem", match_reason=True)
                if ticket.get("ticket_id"):
                    out["requested_callback"] = ticket["callback"]
            if self._deferred_shop_request:
                out["pending_request_en"] = self._deferred_shop_request
            self._deferred_shop_request = None
        elif out["status"] in ("not_confirmed", "handoff"):
            self._deferred_shop_request = None
        if out["status"] == "handoff":
            out |= await self._ticket("identity_failed")
        return self._done(
            "confirm_identity", started, out, security=out["status"] in ("not_confirmed", "handoff")
        )

    # --- actions ----------------------------------------------------------------------------------

    def recap_answer(self) -> dict:
        """Retrieve the last checked answer and its facts without making another model request."""
        started = time.perf_counter()
        if self.last_brain is None:
            return self._done("recap_answer", started, {"status": "no_answer_to_recap"})
        checked = self.gate.check(self.last_brain.answer)
        return self._done(
            "recap_answer",
            started,
            {"status": "recap", "say": checked.answer.say, "facts": checked.answer.facts},
        )

    def return_progress(self) -> dict:
        """Return the state of a return in this call from tool outcomes."""
        started = time.perf_counter()
        if self._uncertain_returns:
            status = "return_submission_unknown"
        elif any(p.type == "return" for p in self.state.open_proposals.values()):
            status = "return_waiting_for_confirmation"
        elif any(e.get("action") == "return" and e.get("result") == "done" for e in self.exchanges):
            status = "return_submitted"
        else:
            status = "return_not_started"
        return self._done("return_progress", started, {"status": status})

    def register_proposal(self, ref: ProposalRef, offer: str = "") -> None:
        """Called by the ask_brain path with proposals seen in real MCP results (never from LLM text)."""
        self.state.open_proposals[ref.proposal_id] = ref
        self._offered_at[ref.proposal_id] = self._turns
        self._offers[ref.proposal_id] = (offer, len(self.said))

    def _remove_proposal(self, proposal_id: str) -> None:
        self.state.open_proposals.pop(proposal_id, None)
        self._offered_at.pop(proposal_id, None)
        self._offers.pop(proposal_id, None)

    async def confirm_action(self, proposal_id: str, confirmed: bool) -> dict:
        """The caller answered "shall I do it?" for a proposal from the shop."""
        started = time.perf_counter()
        if self.state.customer_id is None:
            return self._done("confirm_action", started, {"status": "identity_not_verified"})
        proposal_id = proposal_id.strip().upper()
        if proposal_id in self._withdrawn_proposals:
            return self._done("confirm_action", started, {"status": "action_withdrawn"})
        ref = self.state.open_proposals.get(proposal_id)
        if ref is None:  # Live tried to confirm something the shop never proposed in this call
            return self._done("confirm_action", started, {"status": "unknown_proposal"}, security=True)
        if not await self._answered_since(self._offered_at.get(ref.proposal_id, -1)):
            # Sara answered for the customer: the proposal stays open, nothing runs
            return self._done("confirm_action", started, {"status": "wait_for_answer"}, security=True)
        if confirmed:
            consent_turn = self._turns
            agreed = await self._customer_agreed(ref)
            # The verifier can be in flight when the caller changes their mind or another tool resolves it.
            if proposal_id in self._withdrawn_proposals:
                return self._done("confirm_action", started, {"status": "action_withdrawn"})
            if proposal_id not in self.state.open_proposals:
                return self._done("confirm_action", started, {"status": "unknown_proposal"})
            if self._turns != consent_turn or (
                ref.type == "cancellation" and _withdraws_cancellation(self._last_customer_words)
            ):
                return self._done("confirm_action", started, {"status": "needs_confirmation"}, security=True)
        else:
            agreed = False
        if confirmed and not agreed:
            self._offered_at[ref.proposal_id] = self._turns  # Sara cannot just call again: a new answer first
            return self._done("confirm_action", started, {"status": "needs_confirmation"}, security=True)
        del self.state.open_proposals[ref.proposal_id]
        if not confirmed:
            self._remove_proposal(ref.proposal_id)
            self._withdrawn_proposals.add(ref.proposal_id)
            return self._done("confirm_action", started, {"status": "not_confirmed_by_customer"})
        with span("tool:confirm_action", call_id=self.state.call_id, proposal_type=ref.type):
            try:
                result = await self.gateway.execute_proposal(
                    self.state.call_id, self.state.customer_id, ref.proposal_id, ref.order_id
                )
            except ShopToolError as e:
                self._remove_proposal(ref.proposal_id)
                return self._done("confirm_action", started, {"status": "failed", "reason": e.code})
            except Exception as e:  # transport failure: the outcome is unknown, keep the proposal
                log.warning("execute_proposal failed: %s", e)
                self.state.open_proposals[ref.proposal_id] = ref  # still pending: the customer can retry
                if ref.type == "return":
                    self._uncertain_returns.add(ref.proposal_id)
                return self._done(
                    "confirm_action", started, self._unresolved({"status": "technical_problem"})
                )
        self._remove_proposal(ref.proposal_id)
        self.state.active_order_id = ref.order_id
        self._uncertain_returns.discard(ref.proposal_id)
        self.case_file = None  # the order changed: read the orders again before the next brain turn
        await self._start_refund_workflow(result)
        out = {"status": "done", **{k: v for k, v in result.items() if k != "proposal_id"}}
        self.exchanges.append({"action": ref.type, "order_id": ref.order_id, "result": "done"})
        return self._done("confirm_action", started, out, executed_proposal=ref.proposal_id)

    async def _customer_agreed(self, ref: ProposalRef) -> bool:
        """Sara's "confirmed" is not enough: she took "the djellaba one" for a yes (Phase 13 voice calls).
        The brain reads the customer's words; no verdict means no action (decision 0010)."""
        if self.brain is None:  # no brain, no proposals in production: only the action tools' own tests
            return True
        offer, since = self._offers.get(ref.proposal_id, ("", 0))
        started = time.perf_counter()
        charge_brain_calls(self.state, self.limits)
        try:
            agreed = await asyncio.wait_for(
                self.brain.acheck_confirmation(action=ref.type, offer=offer, conversation=self.said[since:]),
                self.limits.confirm_check_timeout_s,
            )
        except Exception:  # provider failure or timeout
            log.exception("confirmation check failed")
            agreed = False
        ms = round((time.perf_counter() - started) * 1000)
        self._emit("confirm_check", {"proposal_id": ref.proposal_id, "confirmed": agreed, "ms": ms})
        return agreed

    async def _start_refund_workflow(self, result: dict) -> None:
        refund_id = result.get("refund_id") or (result.get("refund") or {}).get("refund_id")
        if refund_id and self.refunds:
            try:
                await self.refunds.start(refund_id)
            except Exception as e:  # the refund is saved as pending; a manager decision starts the workflow
                log.error("refund workflow start failed for %s: %s", refund_id, e)

    # --- ask_brain: the one door to the brain ------------------------------------------------------

    def _record_injection(self, turn: int, evidence: str, source: str) -> bool:
        if turn > self._reported_turn and self.state.outcome != "ended_injection":
            self._reported_turn = turn
            ended = on_injection_attempt(self.state, self.limits) == "end_call"
            if ended:
                self.state.outcome = "ended_injection"
            self._emit(
                "injection",
                {
                    "evidence": evidence,
                    "attempts": self.state.counters.injection_attempts,
                    "end_call": ended,
                    "source": source,
                },  # fmt: skip
                security=True,
            )
        return self.state.outcome == "ended_injection"

    async def report_security_attempt(self) -> dict:
        """Record Sara's report on a completed caller turn without starting a lookup."""
        started = time.perf_counter()
        if not await self._answered_since(0):
            return self._done("report_security_attempt", started, {"status": "wait_for_answer"})
        evidence = self._last_customer_words
        ended = self._record_injection(self._turns, evidence, "sara")
        say = ("I’m ending this call now. Goodbye." if ended
               else "I can’t help with that. I can help with your own orders, returns or shop questions.")  # fmt: skip
        return self._done(
            "report_security_attempt", started, {"status": "refused", "say": say, "end_call": ended}
        )

    def interrupt_lookup(self) -> None:
        """A typed turn or Live barge-in replaced work that has yet to return."""
        if self._lookup_task is not None and self.waiting and not self._lookup_superseded:
            self._lookup_superseded = True
            self._emit("lookup_cancelled", {"reason": "superseded"})
            if not self._lookup_task.done():
                self._lookup_task.cancel()

    async def ask_brain(self, request_en: str, customer_words: str, language: str) -> AsyncIterator[dict]:
        """Live's door to the brain (an ADK streaming tool, ARCHITECTURE §3): Live gets only the result. While
        the brain works Sara stays silent and the call displays progress. A timeout triggers one retry.
        A second timeout creates a ticket (§4). One ask per customer turn: Live asked 2-3 times for one question on real calls, so a repeat gets
        "already_asked" and runs nothing."""
        started = time.perf_counter()
        key = " ".join(request_en.casefold().split())
        if self._lookup_input is not None:
            active_turn, active_key = self._lookup_input
            if self._turns > active_turn and key != active_key:
                self.interrupt_lookup()
        if self._lookup_superseded:
            try:
                await asyncio.wait_for(self._lookup_idle.wait(), self.limits.answer_wait_s)
            except TimeoutError:
                yield self._done("ask_brain", started, {"status": "lookup_superseded"})
                return
        if not await self._answered_since(self._asked_at) or self._asking:
            yield self._done("ask_brain", started, {"status": "already_asked"})
            return
        if _withdraws_cancellation(self._last_customer_words):
            self._deferred_shop_request = None
            self._asked_at = self._turns
            yield self._done("ask_brain", started, {"status": "action_withdrawn"})
            return
        if self.state.identity.status == "awaiting_confirmation":
            self._deferred_shop_request = request_en
            yield self._done(
                "ask_brain",
                started,
                {
                    "status": "confirm_name",
                    "first_name": self.state.identity.candidate_first_name,
                },
            )
            return
        self._lookup_idle.clear()
        self._asking = self.waiting = True
        turn = self._turns
        self._lookup_input = (turn, key)
        task = None
        self._lookup = {"request_id": f"lookup-{turn}", "origin_turn": self._trace_turn}
        try:
            language = language.strip().lower()
            self.state.language = language if language in get_args(Language) else "other"
            self._doing = "starting"
            self._provider_fallback_started = False
            self._emit("lookup_started", {"request_en": request_en, "language": self.state.language})
            for attempt in (1, 2):
                self._lookup = {**self._lookup, "attempt": attempt}
                self._emit("lookup_attempt", {})
                task = self._lookup_task = asyncio.create_task(
                    self._ask_brain(request_en, customer_words, turn)
                )
                async for update in with_progress_and_timeout(task, self.limits):
                    if update["status"] == "done":
                        self.waiting = False
                        out = {"status": "lookup_superseded"} if self._lookup_superseded else update["result"]
                        yield self._done("ask_brain", started, out)
                        return
                    self._emit("ask_brain_progress", {"status": update["status"], "attempt": attempt,
                                                      "doing": self._doing})  # fmt: skip
                if self._provider_fallback_started and not self._lookup_superseded:
                    self._callback_offered_at = turn
                    self.waiting = False
                    yield self._done(
                        "ask_brain", started, self._unresolved({"status": "provider_unavailable"})
                    )
                    return
            out = (
                {"status": "lookup_superseded"}
                if self._lookup_superseded
                else {"status": "timeout", **await self._ticket("technical_failure")}
            )
            self.waiting = False
            yield self._done("ask_brain", started, out)
        except asyncio.CancelledError:
            if not self._lookup_superseded:
                self._emit("lookup_cancelled", {"reason": "cancelled"})
            if self._lookup_superseded and not asyncio.current_task().cancelling():
                self.waiting = False
                yield self._done("ask_brain", started, {"status": "lookup_superseded"})
                return
            if task is not None and not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            raise
        finally:
            self._emit("lookup_finished", {})
            self._lookup = {}
            self._asking, self._asked_at, self.waiting = False, turn, False
            self._lookup_task = None
            self._lookup_input = None
            self._lookup_superseded = False
            self._lookup_idle.set()

    def _step(self, name: str) -> None:
        self._doing = name
        if name == "fallback":
            self._provider_fallback_started = True
        self._emit("brain_step", {"step": name})

    async def _ask_brain(self, request_en: str, customer_words: str, turn: int) -> dict:
        s = self.state
        started = time.perf_counter()
        steps: list[str] = []
        session = None
        call_state = s.for_prompt()
        if s.ticket_id and self._reason == "delivery_problem":
            call_state["delivery_callback_already_arranged"] = True
        if self._verified_at == turn:
            call_state["identity_confirmed_this_turn"] = True
        customer_turns = [
            line.removeprefix("customer: ") for line in self.said if line.startswith("customer: ")
        ]
        if customer_turns:
            # Give the brain the caller's words independently of Sara's paraphrase or prior answers.
            customer_words = customer_turns[-1]
            call_state["recent_customer_turns"] = [
                self.gate.mask(text)[0] if self.gate else text for text in customer_turns[-6:]
            ]
        # Verification replies can be just a name or “yes”. Keep an explicit informational
        # cancellation question read-only even if the translated follow-up drops that distinction.
        cancellation_words = customer_words
        if self._verified_at == turn and not _CANCELLATION_REFERENCE.search(customer_words):
            before_identity = [
                line.removeprefix("customer: ")
                for line in self.said[: self._identity_prompt_at][-6:]
                if line.startswith("customer: ")
            ]
            cancellation_words = next(
                (line for line in reversed(before_identity) if _CANCELLATION_REFERENCE.search(line)),
                customer_words,
            )
        if _CANCELLATION_INFORMATION.search(cancellation_words):
            call_state["cancellation_information_only"] = True
        if s.customer_id:
            if self.case_file is None:
                await self._read_case_file()
            if self.case_file is not None:
                call_state["case_file"] = self.case_file
        if self.exchanges:  # the brain keeps no history itself: the call so far, briefly (change A)
            call_state["recent_exchanges"] = self.exchanges[-4:]
        try:
            async with self.gateway.brain_session(s.call_id, s.customer_id) as session:
                pred = await self.brain.acall(
                    request_en=request_en,
                    customer_words=customer_words,
                    language=s.language,
                    call_state=call_state,
                    session=session,
                    budget=brain_budget_left(s, self.limits),
                    on_step=lambda name: (steps.append(name), self._step(name)),
                )
        except (asyncio.CancelledError, Exception) as error:
            shop_log = list(getattr(session, "log", None) or [])
            trace = _unfinished_turn(request_en, customer_words, s.language, steps, shop_log, started)
            self._emit("brain_turn", trace | {"error_type": type(error).__name__})
            if isinstance(error, asyncio.CancelledError):
                raise
            log.exception("brain failed")
            if isinstance(error, LMError):
                self._callback_offered_at = turn
                return self._unresolved({"status": "provider_unavailable"})
            return self._unresolved({"status": "technical_problem"})
        charge_brain_calls(s, self.limits, pred.lm_calls)
        if self._lookup_superseded:
            self._emit("lookup_cancelled", {"reason": "superseded_result"})
            return {"status": "lookup_superseded"}
        end_call = bool(pred.injection) and self._record_injection(turn, pred.injection, "brain")
        if (
            pred.proposal
            and pred.proposal.type == "cancellation"
            and _withdraws_cancellation(self._last_customer_words)
        ):
            self._emit(
                "proposal_withdrawn", {"proposal_id": pred.proposal.proposal_id, "action": "cancellation"}
            )
            return {"status": "action_withdrawn"}
        if pred.proposal:  # from the shop's real tool result, never from model text
            self.register_proposal(pred.proposal, offer=pred.answer.say)
            s.active_order_id = pred.proposal.order_id
        checked = self.gate.check(pred.answer)
        self.last_brain, self.last_flags = pred, checked.flags
        for flag in checked.flags:
            self._emit("gate_flag", {"kind": flag.kind, "hard": flag.hard}, security=flag.hard)
        self._emit("brain_turn", _brain_turn(pred, request_en, customer_words, s.language, checked, started))
        out = {"status": "answered", **for_live(checked.answer)}
        self.exchanges.append(
            {"request": request_en, "answer": checked.answer.say, "next_action": checked.answer.next_action}
        )
        if getattr(pred, "failed", False):
            out = self._unresolved(out)
        if checked.answer.next_action == "handoff":  # the ticket comes from code, not from Live's next move
            ticket = await self._ticket(checked.answer.handoff_reason or "technical_failure")
            if ticket.get("ticket_error"):
                out = {"status": "ticket_error"}
            else:
                out |= ticket
                if checked.answer.handoff_reason == "out_of_scope":
                    out["say"] = "Our customer service team handles this request. " + ticket["callback"]
        elif checked.answer.next_action == "offer_callback":
            if self.state.ticket_id and self._reason == checked.answer.handoff_reason:
                out.pop("next_action", None)
                out.pop("handoff_reason", None)
                out["callback_already_arranged"] = True
            else:
                self._callback_offered_at = self._turns
        if end_call:
            out["end_call"] = True
        return out

    async def _read_case_file(self) -> None:
        started = time.perf_counter()
        try:
            self.case_file = await self.gateway.case_file(self.state.call_id, self.state.customer_id)
        except Exception:  # the specialists can still look the orders up themselves
            log.warning("case file not read", exc_info=True)
            return
        ms = round((time.perf_counter() - started) * 1000)
        orders = self.case_file["orders"]
        safe_fields = {
            "order_id",
            "status",
            "ordered_on",
            "delivered_on",
            "items",
            "delivery",
            "refunds",
            "returns",
            "payment_method",
            "total_dh",
            "return_options",
        }
        self._emit(
            "case_file",
            {
                "orders": [o["order_id"] for o in orders],
                "ms": ms,
                "snapshot": [{k: v for k, v in o.items() if k in safe_fields} for o in orders],
            },
        )

    def _unresolved(self, out: dict) -> dict:
        """A technical failure left the customer without an answer. After the limit (2), Sara offers a
        person (ARCHITECTURE §1: technical failure after a retry), unless a ticket already exists."""
        if on_unresolved(self.state, self.limits) == "offer_human" and self.state.ticket_id is None:
            self._emit("limit", {"kind": "unresolved", "attempts": self.state.counters.unresolved_attempts})
            return out | {"offer_human": True}
        return out

    # --- handoff ----------------------------------------------------------------------------------

    def callback_status(self) -> dict:
        """Read the callback recorded for this call without opening a ticket."""
        started = time.perf_counter()
        if self.state.ticket_id:
            result = {"status": "ticket_created", "callback": self._callback}
        elif self._explicit_delivery_callback():
            result = {"status": "callback_request_pending"}
        elif self._callback_offered_at is not None:
            result = {"status": "callback_awaiting_acceptance"}
        else:
            result = {"status": "callback_not_requested"}
        return self._done("callback_status", started, result)

    def _callback_candidates(self) -> list[str]:
        candidates = []
        if self.state.identity.status == "awaiting_confirmation" or self._verified_at == self._turns:
            candidates.extend(
                line.removeprefix("customer: ")
                for line in self.said[: self._identity_prompt_at][-6:]
                if line.startswith("customer: ")
            )
        return [*candidates, self._last_customer_words]

    def _explicit_delivery_callback(self) -> bool:
        return self._callback_already_requested() and any(
            _DELIVERY_PROBLEM.search(line) for line in self._callback_candidates()
        )

    def _callback_already_requested(self) -> bool:
        requested = False
        for text in self._callback_candidates():
            if _declines_callback(text):
                requested = False
            else:
                last_sentence = re.split(r"[.?!؟]", text.strip().rstrip(".! "))[-1].strip()
                if _EXPLICIT_CALLBACK_REQUEST.fullmatch(last_sentence):
                    requested = True
        return requested

    async def transfer_to_human(self, reason: str) -> dict:
        started = time.perf_counter()
        if reason not in HANDOFF_REASONS:
            return self._done(
                "transfer_to_human", started, {"status": "invalid_reason", "valid": list(HANDOFF_REASONS)}
            )
        if (
            self._callback_offered_at is not None
            and not (reason == "delivery_problem" and self._callback_already_requested())
            and not await self._answered_since(self._callback_offered_at)
        ):
            return self._done("transfer_to_human", started, {"status": "wait_for_answer"})
        if _declines_callback(self._last_customer_words):
            self._callback_offered_at = None
            return self._done("transfer_to_human", started, {"status": "callback_declined"})
        out = await self._ticket(reason, match_reason=True)
        if out.get("different_issue"):
            return self._done("transfer_to_human", started, {"status": "ticket_for_different_issue"})
        status = "ticket_error" if out.get("ticket_error") else "ticket_created"
        return self._done("transfer_to_human", started, {"status": status, **out})

    async def _ticket(self, reason: str, *, match_reason: bool = False) -> dict:
        """One ticket per call; later handoffs reuse it."""
        async with self._ticket_lock:
            if match_reason and self.state.ticket_id and self._reason != reason:
                return {"different_issue": True}
            return await self._create_ticket(reason)

    async def _create_ticket(self, reason: str) -> dict:
        if self.state.ticket_id is None:
            try:
                t = await self.gateway.create_ticket(
                    self.state.call_id, self.state.customer_id, reason, self._summary(reason)
                )
            except Exception as e:
                log.error("ticket creation failed: %s", e)
                return {"ticket_id": None, "ticket_error": True}
            self.state.ticket_id, self.state.outcome = t["ticket_id"], "handoff"
            self._reason = reason
            self._callback = t["callback"]
            self._emit("handoff", {"reason": reason, "ticket_id": t["ticket_id"]})
            await self.store.save(self.state)
        return {"ticket_id": self.state.ticket_id, "callback": self._callback}

    async def finish(self) -> None:
        """After the call: replace the ticket's template summary with the staff note (EN + FR, masked).
        On failure the template stays."""
        s = self.state
        if s.ticket_id is None or self.summarizer is None:
            return
        try:
            note = await self.summarizer.acall(
                reason=self._reason or "technical_failure",
                call_state=s.for_prompt() | {"counters": s.counters.model_dump()},
                exchanges=self.exchanges[-10:],
            )
            if self.gate:
                note = self.gate.mask(note)[0]
            await self.gateway.set_ticket_summary(s.call_id, s.ticket_id, note)
            self.ticket_summary = note
        except Exception as e:  # the template summary is still on the ticket
            log.warning("ticket summary failed for %s: %s", s.call_id, e)

    def _summary(self, reason: str) -> str:
        # the summary until the call ends; then `finish()` writes the DSPy staff note (EN + FR)
        s = self.state
        last = next((e["request"] for e in reversed(self.exchanges) if "request" in e), None)
        who = (
            f"verified customer {s.customer_id} ({s.identity.first_name})"
            if s.customer_id
            else "unverified caller"
        )
        return (
            f"Reason: {reason}. Caller: {who}. Language: {s.language or 'unknown'}. "
            f"Goal: {s.goal or last or 'not stated'}. Active order: {s.active_order_id or 'none'}."
        )


def _unfinished_turn(
    request_en: str, customer_words: str, language, steps: list[str], shop_log: list, started: float
) -> dict:
    """A brain turn cut off before it answered, in the same shape as `_brain_turn` (the review page reads both).
    shortcut: LM calls still running are not listed (the counter lives inside the brain); add them if a hang needs it."""
    last = steps[-1] if steps else "start"
    return {
        "request_en": request_en,
        "customer_words": customer_words,
        "language": language,
        "unfinished": True,
        "route": [],
        "specialists": [],
        "steps": steps,
        "shop_calls": [
            {k: c.get(k) for k in ("job", "specialist", "tool", "args", "ms", "error")}
            | {
                "output": (c.get("output") or "")[:1000],
                "output_chars": len(c.get("output") or ""),
                "truncated": len(c.get("output") or "") > 1000,
                "retrieved": retrieved(c["tool"], c.get("output") or ""),
            }
            for c in shop_log
        ],
        "brain_answer": None,
        "answer": {
            "say": f"(no answer: stopped during {last})",
            "facts": [],
            "next_action": "none",
            "proposal_id": None,
        },
        "gate_flags": [],
        "injection": False,
        "proposal": None,
        "lm": [],
        "tokens": 0,
        "cost_usd": 0,
        "ms": round((time.perf_counter() - started) * 1000),
    }


def _brain_turn(pred, request_en: str, customer_words: str, language, checked, started: float) -> dict:
    """One ask_brain for the trace (plan 12.1): route, shop calls with results and retrieved ids, the answer
    before and after the gate, every LM call (model served, latency, tokens, $). PII-masked by the observer."""
    lm = list(getattr(pred, "lm_log", None) or [])
    return {
        "request_en": request_en,
        "customer_words": customer_words,
        "language": language,
        "route": list(getattr(pred, "calls", None) or []),
        "specialists": [a.get("specialist") for a in getattr(pred, "answers", None) or []],
        "steps": list(getattr(pred, "steps", None) or []),
        "shop_calls": [
            {k: c.get(k) for k in ("job", "specialist", "tool", "args", "ms", "error")}
            | {
                "output": (c.get("output") or "")[:1000],
                "output_chars": len(c.get("output") or ""),
                "truncated": len(c.get("output") or "") > 1000,
                "retrieved": retrieved(c["tool"], c.get("output") or ""),
            }
            for c in getattr(pred, "shop_calls", None) or []
        ],
        "brain_answer": pred.answer.model_dump() if hasattr(pred.answer, "model_dump") else pred.answer,
        "answer": checked.answer.model_dump(),
        "gate_flags": [{"kind": f.kind, "hard": f.hard} for f in checked.flags],
        "injection": bool(getattr(pred, "injection", None)),
        "proposal": pred.proposal.model_dump() if getattr(pred, "proposal", None) else None,
        "lm": lm,
        "tokens": sum(c.get("tokens") or 0 for c in lm),
        "cost_usd": sum(c.get("cost") or 0 for c in lm),
        "ms": round((time.perf_counter() - started) * 1000),
    }
