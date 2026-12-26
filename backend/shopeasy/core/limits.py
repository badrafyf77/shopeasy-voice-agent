"""Limits engine: every number comes from config/limits.yaml (ARCHITECTURE §4)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Literal

from shopeasy.core.state import CallState


@dataclass(frozen=True)
class Limits:
    specialist_react_turns: int
    parallel_specialists: int
    brain_llm_calls_per_call: int
    ask_brain_progress_update_s: float
    ask_brain_timeout_s: float
    call_warning_min: float
    call_end_min: float
    injection_attempts_end_call: int
    identity_failures_handoff: int
    unresolved_attempts_offer_human: int
    max_active_calls: int
    answer_wait_s: float = 2.0
    confirm_check_timeout_s: float = 10.0
    lookup_turn_budget_s: float = 28.0
    lookup_min_retry_s: float = 5.0

    @classmethod
    def from_config(cls, c: dict[str, Any]) -> Limits:
        return cls(
            specialist_react_turns=c["brain"]["specialist_react_turns"],
            parallel_specialists=c["brain"]["parallel_specialists"],
            brain_llm_calls_per_call=c["brain"]["llm_calls_per_call"],
            ask_brain_progress_update_s=c["ask_brain"]["progress_update_s"],
            ask_brain_timeout_s=c["ask_brain"]["timeout_s"],
            call_warning_min=c["call"]["warning_min"],
            call_end_min=c["call"]["end_min"],
            injection_attempts_end_call=c["counters"]["injection_attempts_end_call"],
            identity_failures_handoff=c["counters"]["identity_failures_handoff"],
            unresolved_attempts_offer_human=c["counters"]["unresolved_attempts_offer_human"],
            max_active_calls=c["call"]["max_active"],
            answer_wait_s=c["live"]["answer_wait_s"],
            confirm_check_timeout_s=c["live"]["confirm_check_timeout_s"],
            lookup_turn_budget_s=c["ask_brain"].get("turn_budget_s", 28.0),
            lookup_min_retry_s=c["ask_brain"].get("min_retry_s", 5.0),
        )


class CallTimer:
    """`check()` → ok · warn (once, at 13 min) · end (at 15 min)."""

    def __init__(self, limits: Limits, now: Callable[[], float] = time.monotonic):
        self._limits, self._now, self._start, self._warned = limits, now, now(), False

    def elapsed_min(self) -> float:
        return (self._now() - self._start) / 60

    def check(self) -> Literal["ok", "warn", "end"]:
        elapsed = self.elapsed_min()
        if elapsed >= self._limits.call_end_min:
            return "end"
        if elapsed >= self._limits.call_warning_min and not self._warned:
            self._warned = True
            return "warn"
        return "ok"


def on_injection_attempt(state: CallState, limits: Limits) -> Literal["refuse", "end_call"]:
    state.counters.injection_attempts += 1
    return "end_call" if state.counters.injection_attempts >= limits.injection_attempts_end_call else "refuse"


def on_unresolved(state: CallState, limits: Limits) -> Literal["retry", "offer_human"]:
    state.counters.unresolved_attempts += 1
    return (
        "offer_human"
        if state.counters.unresolved_attempts >= limits.unresolved_attempts_offer_human
        else "retry"
    )


def charge_brain_calls(state: CallState, limits: Limits, n: int = 1) -> bool:
    """Count n brain LLM calls; False once the per-call budget is exceeded."""
    state.counters.brain_llm_calls += n
    return state.counters.brain_llm_calls <= limits.brain_llm_calls_per_call


def brain_budget_left(state: CallState, limits: Limits) -> int:
    return max(0, limits.brain_llm_calls_per_call - state.counters.brain_llm_calls)


async def with_progress_and_timeout(
    task: asyncio.Task, limits: Limits, *, timeout_s: float | None = None
) -> AsyncIterator[dict]:
    """Return one progress event at most and cancel work when its allocated time runs out."""
    total = limits.ask_brain_timeout_s if timeout_s is None else timeout_s
    deadline = time.monotonic() + total
    progress = limits.ask_brain_progress_update_s
    if 0 < progress < total:
        done, _ = await asyncio.wait({task}, timeout=progress)
        if done:
            yield {"status": "done", "result": task.result()}
            return
        yield {"status": "still_working"}
    done, _ = await asyncio.wait({task}, timeout=max(0.0, deadline - time.monotonic()))
    if done:
        yield {"status": "done", "result": task.result()}
        return
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    yield {"status": "timeout"}
