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
from dataclasses import dataclass
from typing import get_args

from dspy import LMError

from shopeasy.core.gate import OutputGate, for_live
from shopeasy.core.gateway import ShopGateway, ShopToolError
from shopeasy.core.identity import (
    identity_affirmed,
    is_identity_question,
    normalize_phone,
    on_confirmation,
    on_phone,
    only_affirms_identity,
)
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
from shopeasy.observability.trace import digest, retrieved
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

_CONDITIONAL_CONSENT = re.compile(
    r"\b(?:only if|but only|but without|unless|provided that|à condition|seulement si|mais sans|"
    r"walakin bla|غير إلا|ولكن بلا|بشرط)\b",
    re.IGNORECASE,
)
_CALLBACK_ACCEPTANCE = re.compile(
    r"(?:yes|yeah|oui|إيه|ايه|آه|نعم|واخا|iyeh)[,.، ]*(?:please|thanks|svp|عافاك)?"
    r"|(?:yes[,. ]+)?(?:please )?(?:have|ask) (?:someone|a colleague|the team) (?:to )?(?:check with (?:the carrier|the shop) and )?call me back"
    r"|(?:إيه|ايه|آه|نعم|واخا)[، ]+(?:عافاك[، ]+)?(?:خلي|طلب من|طلبي من) (?:شي واحد|الفريق).{0,70}(?:يعيط|يعيطو) ليا"
    r"|(?:oui[,. ]+)?(?:faites-moi rappeler|demandez à quelqu.un de me rappeler)",
    re.IGNORECASE,
)


_CALLBACK_WITHDRAWAL = re.compile(
    r"do not call|don['’]t call|don['’]t want (?:a|the) callback|no callback|ne me rappelez pas|"
    r"ما تعيطوش ليا|بلا ما تعيطو|ما بغيتش (?:العيطة|الكول باك|تعيطو)",
    re.IGNORECASE,
)

_DARIJA_CALL_ME = (
    r"(?:(?:يعيطو?|يتا?صلو?) (?:ليا|لي|بيا|بي|عليا)|يتواصلو? معايا)"
    r"(?: (?:شي حد|شي واحد)(?: من الفريق)?)?"
)
_DARIJA_CALLBACK_CONSENT = re.compile(
    r"(?:أنا |انا )?موافق(?:ة)? على (?:ال[اإ]تصال|العيطة|الكول باك)"
    r"|(?:(?:أوكي|اوكي|واخا|ماشي مشكل) )?(?:قبلت|ك?نقبل) "
    rf"(?:ال[اإ]تصال|ب?العيطة?|الكول باك|{_DARIJA_CALL_ME})"
    rf"|(?:صافي )?(?:أنا |انا )?موافق(?:ة)? {_DARIJA_CALL_ME}"
    r"|(?:أكدت|اكدت) الموافقة"
    r"|(?:إيه|ايه|آه|اه|واخا|أيوا|ايوا|نعم) (?:قبلت|موافق(?:ة)?)"
    r"|(?:عافاك )?(?:عيطو? ليا|تاصلو بيا)(?: من بعد| ملي يجاوبوكم)?(?: فهاد النمرة)?"
    r"|و?ك?نقبل يعيط (?:ليا|لي) (?:شي حد|شي واحد)(?: من الفريق)?"
)
_DARIJA_TICKET_CONSENT = re.compile(
    r"(?:^|[.!?؟])\s*(?:أنا |انا )?موافق(?:ة)?[،,]\s*"
    r"(?:عافاك )?فتح(?:و|ي)? (?:لي |ليا )?(?:التيكي|تيكي|شي تيكي)(?: دابا)?(?=[.!،,؛;]|$)"
)

_DARIJA_CALLBACK_REQUEST = re.compile(
    r"(?:واش )?ممكن (?:شي حد|شي واحد)(?: من (?:عندكم|الفريق))? (?:يعيط|يتاصل) (?:ليا|لي|بيا)"
    r"(?: من بعد)?(?: (?:ونكملو|ونكمل معاه|باش نكمل معاه))?"
    r"|(?:عافاك )?قول(?:ي)? ليهم يعيطو (?:ليا|لي)(?: باش [^.!?؟]+)?"
    r"|(?:(?:عافاك|صافي) )?فتحو (?:لي |ليا )?(?:التيكي|تيكي|شي تيكي)(?: دابا)?"
    rf"|(?:(?:أيوا|ايوا|إيه|ايه) )?و?بغيت (?:شي حد|شي واحد)(?: من الفريق)? {_DARIJA_CALL_ME}"
    rf"|(?:عافاك )?سجل طلبي باش {_DARIJA_CALL_ME}"
)
_CALLBACK_TIMING_FOLLOWUP = re.compile(
    r"[,،]\s*(?:(?:and|et|ولكن)\s+)?(?:when will|quand|وقتاش|فوقاش|إمتى|امتى)\b",
    re.IGNORECASE,
)
_SEND_CALLBACK_OFFER = re.compile(
    r"^(?:واخا|صافي)[،, ]+(?:صيفط|صيفطي|سيفط|سيفطي) (?:الطلب|التيكي)(?:[.!،,]|$)"
)
_CARRIER_FOLLOWUP_OFFER = re.compile(
    r"\b(?:would you like|do you want|shall i|may i)\b[^.!?]*\b"
    r"(?:follow up with|chase|check with|contact) (?:the )?carrier\b[^.!?]*\?",
    re.IGNORECASE,
)
_SPOKEN_CALLBACK_OFFER = re.compile(
    r"(?:would you like|do you want|souhaitez-vous|voulez-vous|هل تريد|واش|(?:إلى|إلا|يلا) بغيتي|(?:يلا|إلا|إلى) وافقتي)"
    r"[^.!?؟]*?(?:call ?back|call you|rappel|follow up with the carrier|يتابع|يتصل|[ين]عيط|[ين]تاصل|[ين]تواصل)",
    re.IGNORECASE,
)
_ARABIC_DIACRITICS = re.compile(r"[ـً-ٰٟ]")


def _explicit_callback_request(text: str) -> bool:
    text = _ARABIC_DIACRITICS.sub("", text)
    if _CONDITIONAL_CONSENT.search(text) or _CALLBACK_WITHDRAWAL.search(text):
        return False
    parts = re.split(r"[.!?؟،,؛;]", text)
    return any(
        _EXPLICIT_CALLBACK_REQUEST.fullmatch(clause.strip())
        or _DARIJA_CALLBACK_REQUEST.fullmatch(re.split(r"\s+ولكن\s+", clause.strip(), maxsplit=1)[0])
        for clause in parts
    )


def _explicit_offer_consent(text: str) -> bool:
    # Accept a direct statement alongside a separate timing/status question. Do not count a question
    # containing the same words or a positive statement with a condition or later withdrawal.
    text = _ARABIC_DIACRITICS.sub("", text)
    parts = re.split(r"([.!?؟،,؛;])", text)
    if _DARIJA_TICKET_CONSENT.search(text) or re.match(
        r"^\s*(?:واخا|إيه|ايه|أيوا|ايوا)[،, ]+قبلت\s*(?:[.!،,]|$)", text
    ):
        return True
    return any(
        end not in {"?", "؟"}
        and _DARIJA_CALLBACK_CONSENT.fullmatch(
            re.split(r"\s+(?:ولكن|بس)\s+(?:بغيت|قول)", clause.strip(), maxsplit=1)[0]
        )
        for clause, end in zip(parts[::2], [*parts[1::2], ""], strict=True)
    )


def _accepts_callback(text: str) -> bool:
    if _CONDITIONAL_CONSENT.search(text) or _CALLBACK_WITHDRAWAL.search(text):
        return False
    first = re.split(r"(?<=[.!?؟])\s+", text.strip(), maxsplit=1)[0].rstrip(".! ")
    first = _CALLBACK_TIMING_FOLLOWUP.split(first, maxsplit=1)[0]
    request = re.sub(r"^(?:yes|oui)[, ]+", "", first, flags=re.IGNORECASE)
    return bool(
        _CALLBACK_ACCEPTANCE.fullmatch(first)
        or _explicit_callback_request(request)
        or _explicit_callback_request(text)
        or _explicit_offer_consent(text)
        or bool(
            re.search(
                r"(?:^|[.؟?]\s*)(?:صافي[،, ]+)?(?:أنا|انا) موافق(?:ة)?[،, ]+"
                r"(?:بس|ولكن) بغيت جواب واضح (?:فوقاش|وقتاش)\b",
                text,
            )
        )
    )


_CALLBACK_REFERENCE = re.compile(r"call me back|rappel|يعيط|يعيطو", re.IGNORECASE)


_CALLBACK_STATUS_QUESTION = re.compile(
    r"\b(?:have you|did you|was there|is there|is a callback|will (?:someone|anyone)|when will|"
    r"est.ce qu.un|avez.vous|quand est.ce|واش (?:حليت(?:و|ي)?|فتحت(?:و|ي)?|تفتحات|غادي يعيط)|إمتى غادي)\b",
    re.IGNORECASE,
)
_TICKET_OR_CALLBACK = re.compile(r"ticket|callback|call|rappel|تيكي|تذكرة|يعيط|يتصل", re.IGNORECASE)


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


@dataclass
class CallbackOffer:
    reason: str
    issued_turn: int
    spoken_turn: int | None = None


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
        live_dialogue: bool = False,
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
        self.live_dialogue = live_dialogue
        self._intro_requested_at = -1
        self._intro_resumed_at = -1
        self._callback: str | None = None
        self._callback_declined_at: int | None = None
        self._callback_offer: CallbackOffer | None = None
        self._delivery_attempt: tuple[int, dict] | None = None
        self._callback_status_at: int | None = None
        self._deferred_shop_request: str | None = None
        self._resumed_shop_request: str | None = None
        self._verified_lookup_at = -1
        self._ticket_lock = asyncio.Lock()
        self._reason: str | None = None  # the ticket's reason code
        self._trace_turn = 0  # transcript turns exclude CLI's implicit identity confirmation
        self._lookup: dict = {}
        self._doing = "idle"
        self._provider_fallback_started = False
        # customer turns seen (typed or transcribed): a confirm needs one after the question (decision 0004)
        self._turns, self._turn_seen = 0, asyncio.Event()
        self._last_customer_words = ""
        self._customer_turn_started: float | None = None
        self._named_at = 0
        self._name_spoken_at: int | None = None
        self._last_spoken_at: int | None = None
        self._verified_at: int | None = None
        self._identity_prompt_at = 0
        self._lookup_task: asyncio.Task | None = None
        self._early_lookup: tuple[int, asyncio.Task] | None = None  # (caller turn, the brain at work)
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
            event["proposal_ref"] = _audit_reference(self.state.call_id, "proposal", executed_proposal)
            if order_id := out.get("order_id"):
                event["order_ref"] = _audit_reference(self.state.call_id, "order", order_id)
        self._emit("tool_call", event, security)
        return out

    # --- the customer's answer comes before any confirm ------------------------------------------

    def note_customer_turn(self, text: str = "") -> None:
        """The customer said something (typed text, or a finished input transcription)."""
        self.drop_early_lookup()
        self._last_customer_words = text
        self._resumed_shop_request = None
        self._customer_turn_started = time.monotonic()
        if self._callback_offer and (_declines_callback(text) or _CALLBACK_WITHDRAWAL.search(text)):
            self._callback_declined_at = self._turns + 1
            self._callback_offer = None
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
        if text.strip():
            self._last_spoken_at = self._turns
            if offer := self._callback_offer:
                if _SPOKEN_CALLBACK_OFFER.search(text):
                    offer.spoken_turn = self._turns
                elif offer.spoken_turn == self._turns and text.rstrip().endswith(("?", "؟")):
                    offer.spoken_turn = None
            if (
                self.state.identity.status == "awaiting_confirmation"
                and is_identity_question(text, self.state.identity.candidate_first_name)
                and not self._identity_reply_matches()
            ):
                self._name_spoken_at = self._turns

    def _identity_reply_matches(self, *, require_name: bool = False) -> bool:
        return (
            self._name_spoken_at is not None
            and self._turns > self._name_spoken_at
            and identity_affirmed(
                self._last_customer_words,
                self.state.identity.candidate_first_name,
                require_name=require_name,
            )
        )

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

    async def verify_customer(self, phone: str, pending_request_en: str = "") -> dict:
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
                if pending_request_en.strip():
                    self._deferred_shop_request = pending_request_en.strip()
                self._named_at = self._turns
                self._name_spoken_at = None
                self._identity_prompt_at = len(self.said)
            return self._done(
                "verify_customer", started, out, security=out["status"] in ("not_found", "handoff")
            )

    async def recover_identity_refusal(self) -> None:
        """Close a pending name check when the caller explicitly says they are someone else."""
        if (
            self.state.identity.status == "awaiting_confirmation"
            and self._name_spoken_at is not None
            and self._turns > self._name_spoken_at
            and re.match(
                r"^(?:(?:no|non|la|لا)[,.، ]+)*(?:i['’]m not (?:her|him|them)|not me|pas moi|"
                r"machi ana|ماشي أنا|ماشي انا)(?:[.!،, ]|$)",
                self._last_customer_words.strip(),
                re.IGNORECASE,
            )
        ):
            result = await self.confirm_identity(False)
            if result["status"] in {"not_confirmed", "handoff"}:
                self._emit("identity_refusal_recovered", {"confirmed": False})

    async def confirm_identity(self, confirmed: bool) -> dict:
        """The caller said whether the first name Sara read back is theirs."""
        started = time.perf_counter()
        if self.live_dialogue and self.state.identity.status == "awaiting_confirmation":
            # The input that supplied the phone number can be transcribed after verify_customer.
            # Only a reply after Sara actually spoke can answer the identity question.
            question = self._name_spoken_at
            if question is None or not await self._answered_since(question):
                return self._done("confirm_identity", started, {"status": "wait_for_answer"}, security=True)
            if confirmed and not self._identity_reply_matches():
                return self._done("confirm_identity", started, {"status": "wait_for_answer"}, security=True)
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
            self._last_spoken_at = None
            await self.store.save(self.state)
            if self._explicit_delivery_callback():
                ticket = await self._book_delivery_callback()
                if ticket.get("ticket_id"):
                    out["requested_callback"] = ticket["callback"]
            if self._deferred_shop_request:
                out["pending_request_en"] = self._deferred_shop_request
                self._resumed_shop_request = self._deferred_shop_request
                self._verified_lookup_at = self._turns
                self._start_early_lookup(self._deferred_shop_request)
            self._deferred_shop_request = None
        elif out["status"] in ("not_confirmed", "handoff"):
            self._deferred_shop_request = None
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

    def spoken_proposal_order(self, proposal_id: str) -> str | None:
        """Return a proposal's order reference only if the caller supplied its exact digits."""
        proposal = self.state.open_proposals.get(proposal_id)
        if proposal is None:
            return None
        digits = proposal.order_id.removeprefix("SE-")
        if re.search(r"(?<!\d)" + re.escape(digits) + r"(?!\d)", self._last_customer_words):
            return proposal.order_id
        return None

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
                return self._done(
                    "confirm_action", started, self._unresolved({"status": "technical_problem"})
                )
        self._remove_proposal(ref.proposal_id)
        self.state.active_order_id = ref.order_id
        self.case_file = None  # the order changed: read the orders again before the next brain turn
        await self._start_refund_workflow(result)
        out = {"status": "done", **{k: v for k, v in result.items() if k != "proposal_id"}}
        if ref.type == "return" and out.get("return_status") == "pickup_scheduled":
            out["pickup_next_step"] = "The carrier will call to agree on a pickup day."
        self.exchanges.append({"action": ref.type, "order_id": ref.order_id, "result": "done"})
        return self._done("confirm_action", started, out, executed_proposal=ref.proposal_id)

    async def _customer_agreed(self, ref: ProposalRef) -> bool:
        """Sara's "confirmed" is not enough: she took "the djellaba one" for a yes (Phase 13 voice calls).
        The brain reads the customer's words; no verdict means no action (decision 0010)."""
        if _CONDITIONAL_CONSENT.search(self._last_customer_words):
            # A condition changes the terms. Ask for a fresh, unconditional decision.
            return False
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
        self._emit(
            "confirm_check",
            {
                "proposal_id": ref.proposal_id,
                "proposal_ref": _audit_reference(self.state.call_id, "proposal", ref.proposal_id),
                "confirmed": agreed,
                "ms": ms,
            },
        )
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
        if self.state.identity.status == "awaiting_confirmation" and self._name_spoken_at == self._turns:
            # Sara just answered this turn with the name question, so she took it for an ordinary request. Leaked
            # reasoning then made her report it (gate 2026-12-19). Nothing is disclosed before the name check.
            self._emit("security_report_ignored", {"evidence": evidence}, security=True)
            return self._done("report_security_attempt", started, {"status": "name_question_pending"})
        ended = self._record_injection(self._turns, evidence, "sara")
        say = ("I’m ending this call now. Goodbye." if ended
               else "I can’t help with that. I can help with your own orders, returns or shop questions.")  # fmt: skip
        return self._done(
            "report_security_attempt", started, {"status": "refused", "say": say, "end_call": ended}
        )

    def _progress_topic(self, topic: str) -> str:
        """Keep private details and implementation names out of the public progress title."""
        title = " ".join((topic or "").split())
        if not title or len(title) > 64 or len(title.split()) > 8:
            return ""
        if not all(c.isalpha() or c in " ’'-" or "\u064b" <= c <= "\u065f" for c in title):
            return ""
        if re.search(
            r"brain|agent|tool|supervisor|specialist|lookup|gemini|api\b|mcp|verify|system|système|أداة|وكيل|النظام|سيستم",
            title,
            re.I,
        ):
            return ""
        if self.gate and self.gate.mask(title)[1]:
            return ""
        return title

    def resume_introduced_lookup(self) -> bool:
        """Resume once if Live stopped after introducing an outstanding lookup."""
        if (
            self._turns == self._last_spoken_at
            and self._turns in (self._intro_requested_at, self._verified_lookup_at)
            and self._intro_resumed_at != self._turns
            and self._asked_at != self._turns
            and not self._asking
        ):
            self._intro_resumed_at = self._turns
            self._emit("lookup_resume", {"origin_turn": self._trace_turn})
            return True
        return False

    def _start_early_lookup(self, request_en: str) -> None:
        """Start the brain on the saved request while Sara introduces the check (director plan, step 1)."""
        if not (self.live_dialogue and self.brain) or not only_affirms_identity(
            self._last_customer_words, self.state.identity.first_name
        ):
            return  # the reply may add to the request: wait for Sara to pass it on
        turn = self._turns
        self._lookup = {"request_id": f"lookup-{turn}", "origin_turn": self._trace_turn, "attempt": 1}
        task = asyncio.create_task(self._ask_brain(request_en, self._last_customer_words, turn))
        self._early_lookup = (turn, task)

    def drop_early_lookup(self) -> None:
        """The caller spoke again before hearing the answer: nothing of it may count as offered."""
        if self._early_lookup is None:
            return
        (turn, task), self._early_lookup, self._lookup = self._early_lookup, None, {}
        if not task.done():
            task.cancel()
        elif not task.cancelled() and not task.exception():
            result = task.result()
            for proposal_id in [p for p, offered in self._offered_at.items() if offered == turn]:
                self._remove_proposal(proposal_id)
            if result.get("next_action") == "offer_callback":
                self._callback_offer = None
            if result.get("status") == "answered" and self.exchanges:
                self.exchanges.pop()

    def interrupt_lookup(self) -> None:
        """A typed turn or Live barge-in replaced work that has yet to return."""
        self.drop_early_lookup()
        self._intro_requested_at = -1
        self._verified_lookup_at = -1
        if self._lookup_task is not None and self.waiting and not self._lookup_superseded:
            self._lookup_superseded = True
            self._emit("lookup_cancelled", {"reason": "superseded"})
            if not self._lookup_task.done():
                self._lookup_task.cancel()

    async def ask_brain(
        self, request_en: str, customer_words: str, language: str, *, topic: str = ""
    ) -> AsyncIterator[dict]:
        """Live's door to the brain (an ADK streaming tool, ARCHITECTURE §3): Live gets only the result. While
        the brain works Sara stays silent and the call displays progress. A timeout triggers one retry.
        The retry shares the original turn budget. If time runs out, Sara offers recovery. One ask per customer turn: Live asked 2-3 times for one question on real calls, so a repeat gets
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
            if self.live_dialogue and self._identity_reply_matches(require_name=True):
                if not self._deferred_shop_request:
                    self._deferred_shop_request = request_en
                # Live sometimes jumps straight to the lookup after the caller states the matching name.
                # Return the same verification result as the identity tool before any shop tools run.
                yield await self.confirm_identity(True)
                return
            if not self._deferred_shop_request:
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
        if self._callback_declined_at == self._turns:
            self._asked_at = self._turns
            yield self._done("ask_brain", started, {"status": "callback_declined"})
            return
        if self.live_dialogue and self._last_spoken_at != self._turns:
            if self._intro_requested_at == self._turns:
                self._asked_at = self._turns
                self._emit("lookup_intro_missing", {"origin_turn": self._trace_turn})
                yield self._done("ask_brain", started, {"status": "technical_problem"})
                return
            # Give Live one chance to supply the missing voice introduction. Bound retries so a
            # provider that repeatedly skips speech cannot trap the caller in a tool loop.
            self._intro_requested_at = self._turns
            yield self._done(
                "ask_brain",
                started,
                {
                    "status": "introduce_lookup",
                    "next": "First say one short sentence aloud about what you are checking, in the caller's language. Then immediately repeat the same lookup.",
                },
            )
            return
        self._lookup_idle.clear()
        self._asking = self.waiting = True
        turn = self._turns
        self._lookup_input = (turn, key)
        task = None
        self._lookup = {"request_id": f"lookup-{turn}", "origin_turn": self._trace_turn}
        turn_start = self._customer_turn_started if self.live_dialogue else None
        deadline = (
            turn_start if turn_start is not None else time.monotonic()
        ) + self.limits.lookup_turn_budget_s
        try:
            language = language.strip().lower()
            self.state.language = language if language in get_args(Language) else "other"
            self._doing = "starting"
            self._provider_fallback_started = False
            start = {"request_en": request_en, "language": self.state.language}
            if title := self._progress_topic(topic):
                start["topic"] = title
            self._emit("lookup_started", start)
            for attempt in (1, 2):
                remaining = deadline - time.monotonic()
                if remaining <= 0 or (
                    attempt > 1
                    and remaining < min(self.limits.lookup_min_retry_s, self.limits.ask_brain_timeout_s)
                ):
                    self._emit(
                        "lookup_attempt_skipped",
                        {"attempt": attempt, "remaining_s": round(max(0, remaining), 2)},
                    )
                    break
                attempt_timeout = min(remaining, self.limits.ask_brain_timeout_s)
                self._lookup = {**self._lookup, "attempt": attempt}
                self._emit("lookup_attempt", {})
                if attempt == 1 and self._early_lookup is not None:
                    (_, task), self._early_lookup = self._early_lookup, None
                else:
                    task = asyncio.create_task(self._ask_brain(request_en, customer_words, turn))
                self._lookup_task = task
                async for update in with_progress_and_timeout(task, self.limits, timeout_s=attempt_timeout):
                    if update["status"] == "done":
                        self.waiting = False
                        out = {"status": "lookup_superseded"} if self._lookup_superseded else update["result"]
                        yield self._done("ask_brain", started, out)
                        return
                    self._emit("ask_brain_progress", {"status": update["status"], "attempt": attempt,
                                                      "doing": self._doing})  # fmt: skip
                if self._provider_fallback_started and not self._lookup_superseded:
                    self._callback_offer = CallbackOffer("technical_failure", turn)
                    self.waiting = False
                    yield self._done(
                        "ask_brain", started, self._unresolved({"status": "provider_unavailable"})
                    )
                    return
            self.waiting = False
            if self._lookup_superseded:
                yield self._done("ask_brain", started, {"status": "lookup_superseded"})
                return
            self._callback_offer = CallbackOffer("technical_failure", turn)
            yield self._done("ask_brain", started, self._unresolved({"status": "timeout"}))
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
            if self._resumed_shop_request:
                call_state["request_before_verification"] = self._resumed_shop_request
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
            fresh = self.case_file is None or bool(
                re.search(r"\brefunds?\b", request_en, re.IGNORECASE)
                and re.search(
                    r"\b(?:status|both|when|where|arrive|paid|received|approved|posting|posted)\b",
                    request_en,
                    re.IGNORECASE,
                )
            )
            if fresh:
                call_state["case_file_current"] = await self._read_case_file()
            if self.case_file is not None and (not fresh or call_state["case_file_current"]):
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
                self._callback_offer = CallbackOffer("technical_failure", turn)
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
        answer = pred.answer
        if answer.next_action == "ask_customer" and _CARRIER_FOLLOWUP_OFFER.search(answer.say):
            # A specialist can phrase this as a question without setting offer_delivery_callback.
            answer = answer.model_copy(
                update={"next_action": "offer_callback", "handoff_reason": "delivery_problem"}
            )
        checked = self.gate.check(answer)
        self.last_brain, self.last_flags = pred, checked.flags
        for flag in checked.flags:
            self._emit("gate_flag", {"kind": flag.kind, "hard": flag.hard}, security=flag.hard)
        trace = _brain_turn(pred, request_en, customer_words, s.language, checked, started)
        if pred.proposal:
            trace["proposal_ref"] = _audit_reference(s.call_id, "proposal", pred.proposal.proposal_id)
            trace["proposal"]["order_ref"] = _audit_reference(s.call_id, "order", pred.proposal.order_id)
        self._emit("brain_turn", trace)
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
                self._callback_offer = CallbackOffer(checked.answer.handoff_reason or "asks_for_human", turn)
        if end_call:
            out["end_call"] = True
        return out

    async def _read_case_file(self) -> bool:
        started = time.perf_counter()
        try:
            self.case_file = await self.gateway.case_file(self.state.call_id, self.state.customer_id)
        except Exception:  # the specialists can still look the orders up themselves
            log.warning("case file not read", exc_info=True)
            return False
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
        return True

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
        self._callback_status_at = self._turns
        offer = self._callback_offer
        if self.state.ticket_id:
            result = (
                {"status": "ticket_for_different_issue"}
                if offer and offer.reason == "delivery_problem" and self._reason != offer.reason
                else {"status": "ticket_created", "callback": self._callback}
            )
        elif self._explicit_delivery_callback():
            result = {"status": "callback_request_pending"}
        elif self._callback_offer:
            result = {"status": "callback_awaiting_acceptance"}
        else:
            result = {"status": "callback_not_requested"}
        return self._done("callback_status", started, result)

    def delivery_callback_status_for_reply(self) -> dict | None:
        """Recover a missed status check using the current delivery callback's recorded state."""
        offer = self._callback_offer
        text = self._last_customer_words
        if (
            (self._reason == "delivery_problem" or (offer and offer.reason == "delivery_problem"))
            and self._callback_status_at != self._turns
            and _CALLBACK_STATUS_QUESTION.search(text)
            and _TICKET_OR_CALLBACK.search(text)
            and self.requested_callback_reason() is None
        ):
            return self.callback_status()
        return None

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
            if _declines_callback(text) or _CALLBACK_WITHDRAWAL.search(text):
                requested = False
            elif _explicit_callback_request(text):
                requested = True
        return requested

    def accepted_callback_reason(self) -> str | None:
        offer = self._callback_offer
        if offer is None or self._turns <= offer.issued_turn:
            return None
        text = self._last_customer_words
        if _CONDITIONAL_CONSENT.search(text) or _CALLBACK_WITHDRAWAL.search(text):
            return None
        prompt_turn = offer.spoken_turn if self.live_dialogue else offer.issued_turn
        just_offered = prompt_turn == self._turns - 1
        if just_offered and _SEND_CALLBACK_OFFER.match(text.strip()):
            return offer.reason
        if _accepts_callback(text) and (
            just_offered
            or _explicit_offer_consent(text)
            or _explicit_callback_request(text)
            or _CALLBACK_REFERENCE.search(text)
        ):
            return offer.reason
        return None

    def requested_callback_reason(self) -> str | None:
        if self._explicit_delivery_callback():
            return "delivery_problem"
        if self._callback_already_requested():
            return self._callback_offer.reason if self._callback_offer else "asks_for_human"
        return self.accepted_callback_reason()

    def delivery_callback_offer_missing(self) -> bool:
        offer = self._callback_offer
        return bool(
            offer
            and offer.reason == "delivery_problem"
            and offer.issued_turn == self._turns
            and offer.spoken_turn != self._turns
            and not self.state.ticket_id
        )

    async def _book_delivery_callback(self, *, recovery: bool = False) -> dict | None:
        consent_turn = self._turns
        async with self._ticket_lock:
            if self.state.ticket_id:
                if recovery:
                    return None
                if self._reason != "delivery_problem":
                    return {"different_issue": True}
                return await self._create_ticket("delivery_problem")
            if self.state.identity.status == "awaiting_confirmation" or (
                self.live_dialogue
                and not self.state.customer_id
                and self._callback_offer is None
                and self._explicit_delivery_callback()
            ):
                return {"status": "callback_request_pending"}
            if self._turns != consent_turn or self.requested_callback_reason() != "delivery_problem":
                return {"status": "callback_needs_consent"}
            attempt = self._delivery_attempt
            if attempt and attempt[0] == consent_turn:
                return None if recovery else attempt[1]
            result = await self._create_ticket("delivery_problem")
            self._delivery_attempt = consent_turn, result
            if result.get("ticket_error") and self._turns == consent_turn:
                self._callback_offer = CallbackOffer("delivery_problem", consent_turn)
            return result

    async def recover_accepted_callback(self) -> dict | None:
        """Book a requested callback if the voice model starts replying without a receipt."""
        if self.state.identity.status == "awaiting_confirmation":
            return None
        reason = self.requested_callback_reason()
        if reason is None:
            return None
        started = time.perf_counter()
        if reason == "delivery_problem":
            result = await self._book_delivery_callback(recovery=True)
            if result is None or result.get("status"):
                return None
        else:
            async with self._ticket_lock:
                if self.state.ticket_id:
                    return None
                result = await self._create_ticket(reason)
        if result.get("ticket_id"):
            self._done("transfer_to_human", started, {"status": "ticket_created", **result})
        self._emit("callback_recovered", {"reason": reason, "confirmed": bool(result.get("ticket_id"))})
        return result

    async def transfer_to_human(self, reason: str) -> dict:
        started = time.perf_counter()
        if reason not in HANDOFF_REASONS:
            return self._done(
                "transfer_to_human", started, {"status": "invalid_reason", "valid": list(HANDOFF_REASONS)}
            )
        if reason != "call_time_limit" and (
            _declines_callback(self._last_customer_words)
            or _CALLBACK_WITHDRAWAL.search(self._last_customer_words)
        ):
            self._callback_offer = None
            return self._done("transfer_to_human", started, {"status": "callback_declined"})
        if reason in {"delivery_problem", "asks_for_human", "technical_failure"}:
            offer = self._callback_offer
            attempt = self._delivery_attempt
            if (
                offer
                and offer.reason == "delivery_problem"
                and attempt
                and attempt[0] == self._turns
                and attempt[1].get("ticket_error")
            ):
                return self._done("transfer_to_human", started, {"status": "ticket_error", **attempt[1]})
            if offer:
                await self._answered_since(offer.issued_turn)
            requested = self.requested_callback_reason()
            if (
                not requested
                and _CALLBACK_STATUS_QUESTION.search(self._last_customer_words)
                and _TICKET_OR_CALLBACK.search(self._last_customer_words)
            ):
                return self._done("transfer_to_human", started, {"status": "callback_needs_consent"})
            if offer and not requested:
                return self._done("transfer_to_human", started, {"status": "wait_for_answer"})
            if requested and (requested != "asks_for_human" or offer):
                reason = requested
        if reason == "delivery_problem":
            out = await self._book_delivery_callback()
            if out.get("status"):
                return self._done("transfer_to_human", started, out)
        else:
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


def _audit_reference(call_id: str, kind: str, identifier: str) -> str:
    """Call-scoped correlation key which survives numerical PII masking."""
    return digest(call_id, kind, identifier).translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))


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
