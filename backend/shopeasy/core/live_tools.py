"""Code side of Gemini Live's fast tools (ARCHITECTURE §2). Phase 5 declares them to ADK.

Live only decides *when* to call them; every decision is made here: the identity state machine,
which proposals exist, what gets executed, when a ticket is created. Results are small dicts with a
`status` that Sara's instruction maps to what she says.
"""

from __future__ import annotations

import logging
import time

from shopeasy.core.gateway import ShopGateway, ShopToolError
from shopeasy.core.identity import normalize_phone, on_confirmation, on_phone
from shopeasy.core.limits import Limits
from shopeasy.core.state import CallState, CallStore, ProposalRef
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
    ):
        self.state, self.store, self.gateway, self.limits, self.observer = (
            state,
            store,
            gateway,
            limits,
            observer,
        )
        self._callback: str | None = None

    def _emit(self, kind: str, data: dict, security: bool = False) -> None:
        if self.observer:
            self.observer.emit(self.state.call_id, kind, data, security=security)

    def _done(self, tool: str, started: float, out: dict, security: bool = False) -> dict:
        self._emit(
            "tool_call", {"tool": tool, "ms": round((time.perf_counter() - started) * 1000), **out}, security
        )
        return out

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
            return self._done(
                "verify_customer", started, out, security=out["status"] in ("not_found", "handoff")
            )

    async def confirm_identity(self, confirmed: bool) -> dict:
        """The caller said whether the first name Sara read back is theirs."""
        started = time.perf_counter()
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

    async def confirm_action(self, proposal_id: str, confirmed: bool) -> dict:
        """The caller answered "shall I do it?" for a proposal from the shop."""
        started = time.perf_counter()
        if self.state.customer_id is None:
            return self._done("confirm_action", started, {"status": "identity_not_verified"})
        ref = self.state.open_proposals.get(proposal_id.strip().upper())
        if ref is None:  # Live tried to confirm something the shop never proposed in this call
            return self._done("confirm_action", started, {"status": "unknown_proposal"}, security=True)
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
        out = {"status": "done", **{k: v for k, v in result.items() if k != "proposal_id"}}
        return self._done("confirm_action", started, out)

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
