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
    with_progress_and_timeout,
)
from shopeasy.core.state import CallState, CallStore, Language, ProposalRef
from shopeasy.observability.events import Observer, span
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
    ):
        self.state, self.store, self.gateway, self.limits, self.observer = (
            state,
            store,
            gateway,
            limits,
            observer,
        )
        self.brain, self.gate, self.refunds = brain, gate, refunds
        self._callback: str | None = None
        self._doing = "idle"
        # customer turns seen (typed or transcribed): a confirm needs one after the question (decision 0004)
        self._turns, self._turn_seen = 0, asyncio.Event()
        self._named_at = 0
        self._offered_at: dict[str, int] = {}
        self.last_brain = None  # the last brain Prediction and gate flags (agent-brain panel, evals)
        self.last_flags: tuple = ()

    def _emit(self, kind: str, data: dict, security: bool = False) -> None:
        if self.observer:
            self.observer.emit(self.state.call_id, kind, data, security=security)

    def _done(self, tool: str, started: float, out: dict, security: bool = False) -> dict:
        self._emit(
            "tool_call", {"tool": tool, "ms": round((time.perf_counter() - started) * 1000), **out}, security
        )
        return out

    # --- the customer's answer comes before any confirm ------------------------------------------

    def note_customer_turn(self) -> None:
        """The customer said something (typed text, or a finished input transcription)."""
        self._turns += 1
        self._turn_seen.set()
        self._turn_seen = asyncio.Event()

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

    def register_proposal(self, ref: ProposalRef) -> None:
        """Called by the ask_shop path with proposals seen in real MCP results (never from LLM text)."""
        self.state.open_proposals[ref.proposal_id] = ref
        self._offered_at[ref.proposal_id] = self._turns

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
                return self._done("confirm_action", started, {"status": "technical_problem"})
        self.state.active_order_id = ref.order_id
        await self._start_refund_workflow(result)
        out = {"status": "done", **{k: v for k, v in result.items() if k != "proposal_id"}}
        return self._done("confirm_action", started, out)

    async def _start_refund_workflow(self, result: dict) -> None:
        refund_id = result.get("refund_id") or (result.get("refund") or {}).get("refund_id")
        if refund_id and self.refunds:
            try:
                await self.refunds.start(refund_id)
            except Exception as e:  # the refund is saved as pending; a manager decision starts the workflow
                log.error("refund workflow start failed for %s: %s", refund_id, e)

    # --- ask_shop: the one door to the brain ------------------------------------------------------

    async def ask_shop(self, request_en: str, customer_words: str, language: str) -> AsyncIterator[dict]:
        """Live's door to the brain (an ADK streaming tool in Phase 5, ARCHITECTURE §3): the answer if it
        is quick, otherwise a "still_working" update first; after the timeout, a ticket (§4)."""
        started = time.perf_counter()
        language = language.strip().lower()
        self.state.language = language if language in get_args(Language) else "other"
        self._doing = "starting"
        task = asyncio.create_task(self._ask_brain(request_en, customer_words))
        async for update in with_progress_and_timeout(task, self.limits):
            if update["status"] == "done":
                yield self._done("ask_shop", started, update["result"])
            elif update["status"] == "still_working":
                yield {"status": "still_working", "doing": self._doing}
            else:
                out = {"status": "timeout", **await self._ticket("technical_failure")}
                yield self._done("ask_shop", started, out)

    def _step(self, name: str) -> None:
        self._doing = name
        self._emit("brain_step", {"step": name})

    async def _ask_brain(self, request_en: str, customer_words: str) -> dict:
        s = self.state
        try:
            async with self.gateway.brain_session(s.call_id, s.customer_id) as session:
                pred = await self.brain.acall(
                    request_en=request_en,
                    customer_words=customer_words,
                    language=s.language,
                    call_state=s.for_prompt(),
                    session=session,
                    budget=brain_budget_left(s, self.limits),
                    on_step=self._step,
                )
        except Exception:
            log.exception("brain failed")
            return {"status": "technical_problem"}
        charge_brain_calls(s, self.limits, pred.lm_calls)
        end_call = False
        if pred.injection:
            end_call = on_injection_attempt(s, self.limits) == "end_call"
            if end_call:
                s.outcome = "ended_injection"
            self._emit(
                "injection",
                {"evidence": pred.injection, "attempts": s.counters.injection_attempts, "end_call": end_call},
                security=True,
            )
        if pred.proposal:  # from the shop's real tool result, never from model text
            self.register_proposal(pred.proposal)
            s.active_order_id = pred.proposal.order_id
        checked = self.gate.check(pred.answer)
        self.last_brain, self.last_flags = pred, checked.flags
        for flag in checked.flags:
            self._emit("gate_flag", {"kind": flag.kind, "hard": flag.hard}, security=flag.hard)
        out = {"status": "answered", **for_live(checked.answer)}
        if checked.answer.next_action == "handoff":  # the ticket comes from code, not from Live's next move
            out |= await self._ticket(checked.answer.handoff_reason or "technical_failure")
        if end_call:
            out["end_call"] = True
        return out

    # --- handoff ----------------------------------------------------------------------------------

    async def transfer_to_human(self, reason: str) -> dict:
        started = time.perf_counter()
        if reason not in HANDOFF_REASONS:
            return self._done(
                "transfer_to_human", started, {"status": "invalid_reason", "valid": list(HANDOFF_REASONS)}
            )
        return self._done(
            "transfer_to_human", started, {"status": "ticket_created", **await self._ticket(reason)}
        )

    async def _ticket(self, reason: str) -> dict:
        """One ticket per call; later handoffs reuse it."""
        if self.state.ticket_id is None:
            try:
                t = await self.gateway.create_ticket(
                    self.state.call_id, self.state.customer_id, reason, self._summary(reason)
                )
            except Exception as e:
                log.error("ticket creation failed: %s", e)
                return {"ticket_id": None, "ticket_error": True}
            self.state.ticket_id, self.state.outcome = t["ticket_id"], "handoff"
            self._emit("handoff", {"reason": reason, "ticket_id": t["ticket_id"]})
            await self.store.save(self.state)
            self._callback = t["callback"]
        return {"ticket_id": self.state.ticket_id, "callback": self._callback}

    def _summary(self, reason: str) -> str:
        # shortcut: template summary; Phase 6 replaces it with a DSPy summary in FR/EN for the staff.
        s = self.state
        who = (
            f"verified customer {s.customer_id} ({s.identity.first_name})"
            if s.customer_id
            else "unverified caller"
        )
        return (
            f"Reason: {reason}. Caller: {who}. Language: {s.language or 'unknown'}. "
            f"Goal: {s.goal or 'not stated'}. Active order: {s.active_order_id or 'none'}."
        )
