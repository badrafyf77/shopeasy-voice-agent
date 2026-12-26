"""Per-call state: structured facts kept outside the conversation history.

Only code writes it, from tool results (identity lookups, MCP results, the brain's checked answers):
never from what an LLM merely said.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from shopeasy.core.identity import Identity

Language = Literal["darija", "fr", "en", "msa", "other"]


class ProposalRef(BaseModel):
    proposal_id: str
    type: Literal["cancellation", "return", "refund"]
    order_id: str


class Counters(BaseModel):
    injection_attempts: int = 0
    unresolved_attempts: int = 0
    brain_llm_calls: int = 0


class CallState(BaseModel):
    call_id: str
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    today: date = Field(
        default_factory=date.today
    )  # the shop's date; evals pin it to the seed's (decision 0008)
    language: Language | None = None
    identity: Identity = Identity()
    goal: str | None = None  # what the customer wants, kept even when Live's history is compressed
    active_order_id: str | None = None
    open_proposals: dict[str, ProposalRef] = {}
    counters: Counters = Counters()
    ticket_id: str | None = None
    ended_at: datetime | None = None
    outcome: str | None = None  # resolved · handoff · ended_injection · time_limit · hung_up

    @property
    def customer_id(self) -> str | None:
        return self.identity.customer_id if self.identity.status == "verified" else None

    def for_prompt(self) -> dict:
        """The compact state the brain gets with every request (no history, no raw tool payloads)."""
        return {
            "today": self.today.strftime("%A %d %B %Y"),
            "language": self.language,
            "verified": self.customer_id is not None,
            "goal": self.goal,
            "active_order_id": self.active_order_id,
            "open_proposals": [p.model_dump() for p in self.open_proposals.values()],
        }

    def record(self) -> dict:
        """Fields persisted in the shop's `calls` table."""
        return {
            "started_at": self.started_at.isoformat(timespec="seconds"),
            "ended_at": self.ended_at.isoformat(timespec="seconds") if self.ended_at else None,
            "customer_id": self.customer_id,
            "language": self.language,
            "outcome": self.outcome,
        }


Persist = Callable[[CallState], Awaitable[None]]


class CallStore:
    """Live calls in memory; the call record is persisted on start, on changes that matter, and on end."""

    def __init__(self, persist: Persist):
        self._calls: dict[str, CallState] = {}
        self._persist = persist
        self._lock = asyncio.Lock()

    async def start(self, call_id: str) -> CallState:
        async with self._lock:
            if call_id in self._calls:
                raise ValueError(f"call {call_id} already exists")
            state = self._calls[call_id] = CallState(call_id=call_id)
        await self._persist(state)
        return state

    def get(self, call_id: str) -> CallState:
        return self._calls[call_id]

    async def save(self, state: CallState) -> None:
        await self._persist(state)

    async def end(self, call_id: str, outcome: str) -> CallState:
        async with self._lock:
            state = self._calls.pop(call_id)
        if state.ended_at is None:
            state.ended_at = datetime.now(UTC)
            state.outcome = state.outcome or outcome
        await self._persist(state)
        return state

    def drop(self, call_id: str) -> None:
        """Free the call's place, also when it failed before it could start or end."""
        self._calls.pop(call_id, None)

    def active(self) -> list[str]:
        return list(self._calls)
