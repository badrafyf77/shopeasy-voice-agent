"""Code side of Gemini Live's fast tools (ARCHITECTURE §2). Phase 5 declares them to ADK.

Live only decides *when* to call them; every decision is made here: the identity state machine,
which proposals exist, what gets executed, when a ticket is created. Results are small dicts with a
`status` that Sara's instruction maps to what she says.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from typing import get_args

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
        self._ticket_lock = asyncio.Lock()
        self._reason: str | None = None  # the ticket's reason code
        self._doing = "idle"
        # customer turns seen (typed or transcribed): a confirm needs one after the question (decision 0004)
        self._turns, self._turn_seen = 0, asyncio.Event()
        self._named_at = 0
        self._asking, self._asked_at = False, -1  # one ask_brain per customer turn (real calls, 2026-12-08)
        self._reported_turn = 0
        self.greeting_cut = False  # the caller talked over the greeting: they never heard it is recorded
        self.waiting, self.waiting_since = False, 0.0  # the brain is working on Sara's question (change D)
        self._offered_at: dict[str, int] = {}
        self.said: list[str] = []  # "customer: …" / "sara: …", read by the brain before any action
        self._offers: dict[str, tuple[str, int]] = {}  # proposal → (what was offered, len(said) then)
        self.last_brain = None  # the last brain Prediction and gate flags (agent-brain panel, evals)
        self.last_flags: tuple = ()
        self.exchanges: list[dict] = []  # what the shop was asked and answered: input of the staff summary
        self.case_file: dict | None = (
            None  # the verified customer's orders, read once (change A); None: unread
        )
        self.ticket_summary: str | None = None

    def _emit(self, kind: str, data: dict, security: bool = False) -> None:
        if self.observer:
            self.observer.emit(self.state.call_id, kind, data, security=security)

    def _done(self, tool: str, started: float, out: dict, security: bool = False) -> dict:
        self._emit(
            "tool_call", {"tool": tool, "ms": round((time.perf_counter() - started) * 1000), **out}, security
        )
        return out

    # --- the customer's answer comes before any confirm ------------------------------------------

    def note_customer_turn(self, text: str = "") -> None:
        """The customer said something (typed text, or a finished input transcription)."""
        if text:
            self.said.append(f"customer: {text}")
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
            await self.store.save(self.state)
        if out["status"] == "handoff":
            out |= await self._ticket("identity_failed")
        return self._done(
            "confirm_identity", started, out, security=out["status"] in ("not_confirmed", "handoff")
        )

    # --- actions ----------------------------------------------------------------------------------

    def register_proposal(self, ref: ProposalRef, offer: str = "") -> None:
        """Called by the ask_brain path with proposals seen in real MCP results (never from LLM text)."""
        self.state.open_proposals[ref.proposal_id] = ref
        self._offered_at[ref.proposal_id] = self._turns
        self._offers[ref.proposal_id] = (offer, len(self.said))

    async def confirm_action(self, proposal_id: str, confirmed: bool) -> dict:
        """The caller answered "shall I do it?" for a proposal from the shop."""
        started = time.perf_counter()
        if self.state.customer_id is None:
            return self._done("confirm_action", started, {"status": "identity_not_verified"})
        ref = self.state.open_proposals.get(proposal_id.strip().upper())
        if ref is None:  # Live tried to confirm something the shop never proposed in this call
            return self._done("confirm_action", started, {"status": "unknown_proposal"}, security=True)
        if not await self._answered_since(self._offered_at.get(ref.proposal_id, -1)):
            # Sara answered for the customer: the proposal stays open, nothing runs
            return self._done("confirm_action", started, {"status": "wait_for_answer"}, security=True)
        if confirmed and not await self._customer_agreed(ref):
            self._offered_at[ref.proposal_id] = self._turns  # Sara cannot just call again: a new answer first
            return self._done("confirm_action", started, {"status": "needs_confirmation"}, security=True)
        del self.state.open_proposals[ref.proposal_id]
        if not confirmed:
            return self._done("confirm_action", started, {"status": "not_confirmed_by_customer"})
        with span("tool:confirm_action", call_id=self.state.call_id, proposal_type=ref.type):
            try:
                result = await self.gateway.execute_proposal(
                    self.state.call_id, self.state.customer_id, ref.proposal_id, ref.order_id
                )
            except ShopToolError as e:
                return self._done("confirm_action", started, {"status": "failed", "reason": e.code})
            except Exception as e:  # transport failure: the outcome is unknown, keep the proposal
                log.warning("execute_proposal failed: %s", e)
                self.state.open_proposals[ref.proposal_id] = ref  # still pending: the customer can retry
                return self._done(
                    "confirm_action", started, self._unresolved({"status": "technical_problem"})
                )
        self.state.active_order_id = ref.order_id
        self.case_file = None  # the order changed: read the orders again before the next brain turn
        await self._start_refund_workflow(result)
        out = {"status": "done", **{k: v for k, v in result.items() if k != "proposal_id"}}
        self.exchanges.append({"action": ref.type, "order_id": ref.order_id, "result": "done"})
        return self._done("confirm_action", started, out)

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
        evidence = next((line.removeprefix("customer: ") for line in reversed(self.said)
                         if line.startswith("customer: ")), "")  # fmt: skip
        ended = self._record_injection(self._turns, evidence, "sara")
        say = ("I’m ending this call now. Goodbye." if ended
               else "I can’t help with that. I can help with your own orders, returns or shop questions.")  # fmt: skip
        return self._done(
            "report_security_attempt", started, {"status": "refused", "say": say, "end_call": ended}
        )

    async def ask_brain(self, request_en: str, customer_words: str, language: str) -> AsyncIterator[dict]:
        """Live's door to the brain (an ADK streaming tool, ARCHITECTURE §3): Live gets only the result. While
        the brain works Sara stays silent. Code plays one waiting line if it takes longer
        (`waiting`, live/call.py). After a timeout the brain is asked once more; a second timeout creates a ticket
        (§4). One ask per customer turn: Live asked 2-3 times for one question on real calls, so a repeat gets
        "already_asked" and runs nothing."""
        started = time.perf_counter()
        if self._asking or not await self._answered_since(self._asked_at):
            yield self._done("ask_brain", started, {"status": "already_asked"})
            return
        self._asking, self.waiting, self.waiting_since = True, True, time.monotonic()
        turn = self._turns
        try:
            language = language.strip().lower()
            self.state.language = language if language in get_args(Language) else "other"
            self._doing = "starting"
            for attempt in (1, 2):
                task = asyncio.create_task(self._ask_brain(request_en, customer_words, turn))
                async for update in with_progress_and_timeout(task, self.limits):
                    if update["status"] == "done":
                        self.waiting = False
                        yield self._done("ask_brain", started, update["result"])
                        return
                    self._emit("ask_brain_progress", {"status": update["status"], "attempt": attempt,
                                                      "doing": self._doing})  # fmt: skip
            out = {"status": "timeout", **await self._ticket("technical_failure")}
            self.waiting = False
            yield self._done("ask_brain", started, out)
        finally:
            self._asking, self._asked_at, self.waiting = False, turn, False

    def _step(self, name: str) -> None:
        self._doing = name
        self._emit("brain_step", {"step": name})

    async def _ask_brain(self, request_en: str, customer_words: str, turn: int) -> dict:
        s = self.state
        started = time.perf_counter()
        steps: list[str] = []
        session = None
        call_state = s.for_prompt()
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
        except asyncio.CancelledError:  # timed out (or the call ended): the trace still shows how far it got
            shop_log = list(getattr(session, "log", None) or [])
            self._emit(
                "brain_turn",
                _unfinished_turn(request_en, customer_words, s.language, steps, shop_log, started),
            )
            raise
        except Exception:
            log.exception("brain failed")
            return self._unresolved({"status": "technical_problem"})
        charge_brain_calls(s, self.limits, pred.lm_calls)
        end_call = bool(pred.injection) and self._record_injection(turn, pred.injection, "brain")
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
            out |= await self._ticket(checked.answer.handoff_reason or "technical_failure")
        elif checked.answer.next_action == "offer_callback":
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
        self._emit("case_file", {"orders": [o["order_id"] for o in self.case_file["orders"]], "ms": ms})

    def _unresolved(self, out: dict) -> dict:
        """A technical failure left the customer without an answer. After the limit (2), Sara offers a
        person (ARCHITECTURE §1: technical failure after a retry), unless a ticket already exists."""
        if on_unresolved(self.state, self.limits) == "offer_human" and self.state.ticket_id is None:
            self._emit("limit", {"kind": "unresolved", "attempts": self.state.counters.unresolved_attempts})
            return out | {"offer_human": True}
        return out

    # --- handoff ----------------------------------------------------------------------------------

    async def transfer_to_human(self, reason: str) -> dict:
        started = time.perf_counter()
        if reason not in HANDOFF_REASONS:
            return self._done(
                "transfer_to_human", started, {"status": "invalid_reason", "valid": list(HANDOFF_REASONS)}
            )
        if self._callback_offered_at is not None and not await self._answered_since(
            self._callback_offered_at
        ):
            return self._done("transfer_to_human", started, {"status": "wait_for_answer"})
        out = await self._ticket(reason)
        return self._done("transfer_to_human", started, {"status": "ticket_error" if out.get("ticket_error")
                                                        else "ticket_created", **out})  # fmt: skip

    async def _ticket(self, reason: str) -> dict:
        """One ticket per call; later handoffs reuse it."""
        async with self._ticket_lock:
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
            self._emit("handoff", {"reason": reason, "ticket_id": t["ticket_id"]})
            await self.store.save(self.state)
            self._callback = t["callback"]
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
