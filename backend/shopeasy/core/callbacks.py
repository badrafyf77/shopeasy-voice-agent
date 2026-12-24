"""Callbacks and tickets of one call: what was offered, what the caller accepted, and the one ticket a person
picks up. Part of `CallTools` (core/live_tools.py), which owns the call's turns and reads the replies."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from shopeasy.shop.rules import HANDOFF_REASONS

if TYPE_CHECKING:
    from shopeasy.core.live_tools import CallTools

log = logging.getLogger(__name__)

CALLBACK_QUESTION = "Does the caller want a person from the shop to call them back?"

_DELIVERY_PROBLEM = re.compile(
    r"\b(?:late|delayed)\b|(?:hasn.t|has not|never) arrived|en retard|(?:مازال|ما زال) ما وصل|تأخر|تعطل",
    re.IGNORECASE,
)

CONDITIONAL_CONSENT = re.compile(
    r"\b(?:only if|but only|but without|unless|provided that|à condition|seulement si|mais sans|"
    r"walakin bla|غير إلا|ولكن بلا|بشرط)\b",
    re.IGNORECASE,
)

_CALLBACK_WITHDRAWAL = re.compile(
    r"do not call|don['’]t call|don['’]t want (?:a|the) callback|no callback|ne me rappelez pas|"
    r"ما تعيطوش ليا|بلا ما تعيطو|ما بغيتش (?:العيطة|الكول باك|تعيطو)",
    re.IGNORECASE,
)

CARRIER_FOLLOWUP_OFFER = re.compile(
    r"\b(?:would you like|do you want|shall i|may i)\b[^.!?]*\b"
    r"(?:follow up with|chase|check with|contact) (?:the )?carrier\b[^.!?]*\?",
    re.IGNORECASE,
)
_SPOKEN_CALLBACK_OFFER = re.compile(
    r"(?:would you like|do you want|souhaitez-vous|voulez-vous|هل تريد|واش|(?:إلى|إلا|يلا) بغيتي|(?:يلا|إلا|إلى) وافقتي)"
    r"[^.!?؟]*?(?:call ?back|call you|rappel|follow up with the carrier|يتابع|يتصل|[ين]عيط|[ين]تاصل|[ين]تواصل)",
    re.IGNORECASE,
)


def callback_blocked(text: str) -> bool:
    """Words that stop a yes to a callback: a condition, or taking it back. They can never make one."""
    return bool(CONDITIONAL_CONSENT.search(text) or _CALLBACK_WITHDRAWAL.search(text))


_CALLBACK_STATUS_QUESTION = re.compile(
    r"\b(?:have you|did you|was there|is there|is a callback|will (?:someone|anyone)|when will|"
    r"est.ce qu.un|avez.vous|quand est.ce|واش (?:حليت(?:و|ي)?|فتحت(?:و|ي)?|تفتحات|غادي يعيط)|إمتى غادي)\b",
    re.IGNORECASE,
)
# Decides whether the brain is asked about a callback, never what the caller answered.
_TICKET_OR_CALLBACK = re.compile(
    r"ticket|call|rappel|تيكي|تذكرة|عي\u0651?ط|تا?صل|اتصال|كول باك|\b[tyn]?3[aeiy]{1,3}[t6]", re.IGNORECASE
)


_CALLBACK_DECLINE = re.compile(
    r"(?:no[,. ]+)?(?:thanks[,. ]+)?(?:i (?:do not|don.t) want a callback|please don.t call me back)"
    r"|no(?:[ ,]+thank(?:s| you))?"
    r"|non(?:[ ,]+merci)?|ne me rappelez pas"
    r"|لا(?:[، ]+شكرا)?|ما تعيطوش ليا"
)


def _declines_callback(text: str) -> bool:
    return _CALLBACK_DECLINE.fullmatch(text.strip().casefold().rstrip(".! ")) is not None


@dataclass
class CallbackOffer:
    reason: str
    issued_turn: int
    spoken_turn: int | None = None


class Callbacks:
    def __init__(self, call: CallTools):
        self.call = call
        self.offer: CallbackOffer | None = None
        self.declined_at: int | None = None  # the caller turn that refused the last offer
        self.reason: str | None = None  # the ticket's reason code
        self.ticket_summary: str | None = None  # the staff note
        self._window: str | None = None  # when a person calls back, as the shop said it
        self._status_at: int | None = None
        self._delivery_attempt: tuple[int, dict] | None = None
        self._lock = asyncio.Lock()

    def note_customer_turn(self, text: str) -> None:
        if self.offer and (_declines_callback(text) or _CALLBACK_WITHDRAWAL.search(text)):
            self.declined_at = self.call._turns + 1
            self.offer = None

    def note_sara(self, text: str) -> None:
        if offer := self.offer:
            if _SPOKEN_CALLBACK_OFFER.search(text):
                offer.spoken_turn = self.call._turns
            elif offer.spoken_turn == self.call._turns and text.rstrip().endswith(("?", "؟")):
                offer.spoken_turn = None

    async def status(self) -> dict:
        """Read the callback recorded for this call without opening a ticket."""
        started = time.perf_counter()
        self._status_at = self.call._turns
        offer = self.offer
        if self.call.state.ticket_id:
            result = (
                {"status": "ticket_for_different_issue"}
                if offer and offer.reason == "delivery_problem" and self.reason != offer.reason
                else {"status": "ticket_created", "callback": self._window}
            )
        elif self.call.state.customer_id is None and await self.wants_delivery():
            result = {"status": "callback_request_pending"}
        elif self.offer:
            result = {"status": "callback_awaiting_acceptance"}
        else:
            result = {"status": "callback_not_requested"}
        return self.call._done("callback_status", started, result)

    async def status_for_reply(self) -> dict | None:
        """Recover a missed status check using the current delivery callback's recorded state."""
        offer = self.offer
        text = self.call._last_customer_words
        if (
            (self.reason == "delivery_problem" or (offer and offer.reason == "delivery_problem"))
            and self._status_at != self.call._turns
            and _CALLBACK_STATUS_QUESTION.search(text)
            and _TICKET_OR_CALLBACK.search(text)
            and (await self.call._reply("callback"))[0] != "yes"
        ):
            return await self.status()
        return None

    def _candidates(self) -> list[str]:
        candidates = []
        if (
            self.call.state.identity.status == "awaiting_confirmation"
            or self.call._verified_at == self.call._turns
        ):
            candidates.extend(
                line.removeprefix("customer: ")
                for line in self.call.said[: self.call._identity_prompt_at][-6:]
                if line.startswith("customer: ")
            )
        return [*candidates, self.call._last_customer_words]

    def _in_play(self) -> bool:
        """This turn may hold a yes or no to a callback, so it is worth asking the brain."""
        offer = self.offer
        asked_at = offer and (offer.spoken_turn if self.call.live_dialogue else offer.issued_turn)
        return (asked_at is not None and self.call._turns > asked_at) or any(
            _TICKET_OR_CALLBACK.search(line) for line in self._candidates()
        )

    def _reason_for(self, default: str) -> str:
        if self.offer:
            return self.offer.reason
        late = any(_DELIVERY_PROBLEM.search(line) for line in self._candidates())
        return "delivery_problem" if late else default

    async def wants_delivery(self) -> bool:
        """The caller asked for a callback about a late delivery, possibly before the name question."""
        return (
            self._in_play()
            and self._reason_for("asks_for_human") == "delivery_problem"
            and (await self.call._reply("callback"))[0] == "yes"
        )

    def offer_missing(self) -> bool:
        offer = self.offer
        return bool(
            offer
            and offer.reason == "delivery_problem"
            and offer.issued_turn == self.call._turns
            and offer.spoken_turn != self.call._turns
            and not self.call.state.ticket_id
        )

    async def book_delivery(self, consent_turn: int, *, recovery: bool = False) -> dict | None:
        """`consent_turn` is the caller turn the brain read as a yes."""
        async with self._lock:
            if self.call.state.ticket_id:
                if recovery:
                    return None
                if self.reason != "delivery_problem":
                    return {"different_issue": True}
                return await self._create_ticket("delivery_problem")
            if self.call.state.identity.status == "awaiting_confirmation" or (
                self.call.live_dialogue and not self.call.state.customer_id and self.offer is None
            ):
                return {"status": "callback_request_pending"}
            if self.call._turns != consent_turn:
                return {"status": "callback_needs_consent"}
            attempt = self._delivery_attempt
            if attempt and attempt[0] == consent_turn:
                return None if recovery else attempt[1]
            result = await self._create_ticket("delivery_problem")
            self._delivery_attempt = consent_turn, result
            if result.get("ticket_error") and self.call._turns == consent_turn:
                self.offer = CallbackOffer("delivery_problem", consent_turn)
            return result

    async def recover_accepted(self) -> dict | None:
        """Book a requested callback if the voice model starts replying without a receipt."""
        if self.call.state.identity.status == "awaiting_confirmation" or not self._in_play():
            return None
        answer, _ = await self.call._reply("callback")
        if answer == "no":
            self.offer = None
        if answer != "yes":
            return None
        reason = self._reason_for("asks_for_human")
        started = time.perf_counter()
        if reason == "delivery_problem":
            result = await self.book_delivery(self.call._turns, recovery=True)
            if result is None or result.get("status"):
                return None
        else:
            async with self._lock:
                if self.call.state.ticket_id:
                    return None
                result = await self._create_ticket(reason)
        if result.get("ticket_id"):
            self.call._done("transfer_to_human", started, {"status": "ticket_created", **result})
        self.call._emit("callback_recovered", {"reason": reason, "confirmed": bool(result.get("ticket_id"))})
        return result

    async def transfer_to_human(self, reason: str) -> dict:
        started = time.perf_counter()
        if reason not in HANDOFF_REASONS:
            return self.call._done(
                "transfer_to_human", started, {"status": "invalid_reason", "valid": list(HANDOFF_REASONS)}
            )
        if reason != "call_time_limit" and (
            _declines_callback(self.call._last_customer_words)
            or _CALLBACK_WITHDRAWAL.search(self.call._last_customer_words)
        ):
            self.offer = None
            return self.call._done("transfer_to_human", started, {"status": "callback_declined"})
        if reason in {"delivery_problem", "asks_for_human", "technical_failure"}:
            offer = self.offer
            attempt = self._delivery_attempt
            if (
                offer
                and offer.reason == "delivery_problem"
                and attempt
                and attempt[0] == self.call._turns
                and attempt[1].get("ticket_error")
            ):
                return self.call._done("transfer_to_human", started, {"status": "ticket_error", **attempt[1]})
            unanswered = offer and not await self.call._answered_since(offer.issued_turn)
            if unanswered and not self._in_play():  # else they asked before it was offered
                return self.call._done("transfer_to_human", started, {"status": "wait_for_answer"})
            answer, _ = await self.call._reply("callback")
            if answer == "no":
                self.offer = None
                return self.call._done("transfer_to_human", started, {"status": "callback_declined"})
            if answer == "unclear" or (answer == "error" and unanswered):
                status = "wait_for_answer" if unanswered else "callback_needs_consent"
                return self.call._done("transfer_to_human", started, {"status": status})
            # "error" counts as the yes Sara heard: with the brain down, a person is the only help left
            reason = self._reason_for(reason)
        if reason == "delivery_problem":
            out = await self.book_delivery(self.call._turns)
            if out.get("status"):
                return self.call._done("transfer_to_human", started, out)
        else:
            out = await self.ticket(reason, match_reason=True)
        if out.get("different_issue"):
            return self.call._done("transfer_to_human", started, {"status": "ticket_for_different_issue"})
        status = "ticket_error" if out.get("ticket_error") else "ticket_created"
        return self.call._done("transfer_to_human", started, {"status": status, **out})

    async def ticket(self, reason: str, *, match_reason: bool = False) -> dict:
        """One ticket per call; later handoffs reuse it."""
        async with self._lock:
            if match_reason and self.call.state.ticket_id and self.reason != reason:
                return {"different_issue": True}
            return await self._create_ticket(reason)

    async def _create_ticket(self, reason: str) -> dict:
        if self.call.state.ticket_id is None:
            try:
                t = await self.call.gateway.create_ticket(
                    self.call.state.call_id, self.call.state.customer_id, reason, self._summary(reason)
                )
            except Exception as e:
                log.error("ticket creation failed: %s", e)
                return {"ticket_id": None, "ticket_error": True}
            self.call.state.ticket_id, self.call.state.outcome = t["ticket_id"], "handoff"
            self.reason = reason
            self._window = t["callback"]
            self.call._emit("handoff", {"reason": reason, "ticket_id": t["ticket_id"]})
            await self.call.store.save(self.call.state)
        return {"ticket_id": self.call.state.ticket_id, "callback": self._window}

    async def finish(self) -> None:
        """After the call: replace the ticket's template summary with the staff note (EN + FR, masked).
        On failure the template stays."""
        s = self.call.state
        if s.ticket_id is None or self.call.summarizer is None:
            return
        try:
            note = await self.call.summarizer.acall(
                reason=self.reason or "technical_failure",
                call_state=s.for_prompt() | {"counters": s.counters.model_dump()},
                exchanges=self.call.exchanges[-10:],
            )
            if self.call.gate:
                note = self.call.gate.mask(note)[0]
            await self.call.gateway.set_ticket_summary(s.call_id, s.ticket_id, note)
            self.ticket_summary = note
        except Exception as e:  # the template summary is still on the ticket
            log.warning("ticket summary failed for %s: %s", s.call_id, e)

    def _summary(self, reason: str) -> str:
        # the summary until the call ends; then `finish()` writes the DSPy staff note (EN + FR)
        s = self.call.state
        last = next((e["request"] for e in reversed(self.call.exchanges) if "request" in e), None)
        who = (
            f"verified customer {s.customer_id} ({s.identity.first_name})"
            if s.customer_id
            else "unverified caller"
        )
        return (
            f"Reason: {reason}. Caller: {who}. Language: {s.language or 'unknown'}. "
            f"Goal: {s.goal or last or 'not stated'}. Active order: {s.active_order_id or 'none'}."
        )
