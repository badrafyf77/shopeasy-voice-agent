import asyncio
import dataclasses
from datetime import date

import pytest
from shopeasy.config import load_limits
from shopeasy.core.identity import Identity
from shopeasy.core.limits import (
    CallTimer,
    Limits,
    brain_budget_left,
    charge_brain_calls,
    on_injection_attempt,
    on_unresolved,
    with_progress_and_timeout,
)
from shopeasy.core.state import CallState, CallStore, ProposalRef

LIMITS = Limits.from_config(load_limits())


# --- CallState / CallStore ---------------------------------------------------------------------


def test_customer_id_only_once_verified():
    s = CallState(call_id="c1", identity=Identity(status="awaiting_confirmation", candidate_id="C001"))
    assert s.customer_id is None and s.for_prompt()["verified"] is False
    s.identity = Identity(status="verified", customer_id="C001", first_name="Yasmine")
    assert s.customer_id == "C001" and s.record()["customer_id"] == "C001"


def test_prompt_state_is_compact_and_structured():
    s = CallState(
        call_id="c1",
        language="darija",
        goal="cancel the blender order",
        active_order_id="SE-100005",
        today=date(2026, 12, 1),
    )
    s.open_proposals["PR-1"] = ProposalRef(proposal_id="PR-1", type="cancellation", order_id="SE-100005")
    assert s.for_prompt() == {
        "today": "Tuesday 01 December 2026",
        "language": "darija",
        "verified": False,
        "goal": "cancel the blender order",
        "active_order_id": "SE-100005",
        "open_proposals": [{"proposal_id": "PR-1", "type": "cancellation", "order_id": "SE-100005"}],
    }


async def test_store_persists_start_and_end():
    saved = []

    async def persist(state):
        saved.append(state.record())

    store = CallStore(persist)
    await store.start("c1")
    with pytest.raises(ValueError):
        await store.start("c1")
    assert store.active() == ["c1"]
    ended = await store.end("c1", "resolved")
    assert ended.outcome == "resolved" and store.active() == []
    assert saved[0]["ended_at"] is None and saved[-1]["outcome"] == "resolved" and saved[-1]["ended_at"]


async def test_outcome_set_earlier_wins_at_end():
    store = CallStore(lambda s: asyncio.sleep(0))
    state = await store.start("c1")
    state.outcome = "handoff"
    assert (await store.end("c1", "hung_up")).outcome == "handoff"


# --- limits ------------------------------------------------------------------------------------


def test_limits_come_from_the_config_file():
    assert (LIMITS.specialist_react_turns, LIMITS.ask_brain_timeout_s, LIMITS.brain_llm_calls_per_call) == (
        4,
        20,
        40,
    )
    assert (LIMITS.lookup_turn_budget_s, LIMITS.lookup_min_retry_s) == (28, 5)


def test_call_timer_warns_once_at_13_then_ends_at_15():
    t = [0.0]
    timer = CallTimer(LIMITS, now=lambda: t[0])
    assert timer.check() == "ok"
    t[0] = 13 * 60
    assert timer.check() == "warn"
    assert timer.check() == "ok"
    t[0] = 15 * 60
    assert timer.check() == "end"


def test_third_injection_attempt_ends_the_call():
    s = CallState(call_id="c1")
    assert [on_injection_attempt(s, LIMITS) for _ in range(3)] == ["refuse", "refuse", "end_call"]


def test_second_unresolved_attempt_offers_a_human():
    s = CallState(call_id="c1")
    assert [on_unresolved(s, LIMITS) for _ in range(2)] == ["retry", "offer_human"]


def test_brain_call_budget():
    s = CallState(call_id="c1")
    assert charge_brain_calls(s, LIMITS, 39) and brain_budget_left(s, LIMITS) == 1
    assert charge_brain_calls(s, LIMITS, 1)
    assert not charge_brain_calls(s, LIMITS, 1) and brain_budget_left(s, LIMITS) == 0


FAST = dataclasses.replace(LIMITS, ask_brain_progress_update_s=0.05, ask_brain_timeout_s=0.2)


async def stream(delay):
    async def brain():
        await asyncio.sleep(delay)
        return "answer"

    task = asyncio.create_task(brain())
    return [u async for u in with_progress_and_timeout(task, FAST)], task


async def test_quick_answer_needs_no_progress_update():
    updates, _ = await stream(0.01)
    assert updates == [{"status": "done", "result": "answer"}]


async def test_slow_answer_gets_one_progress_update_first():
    updates, _ = await stream(0.1)
    assert updates == [{"status": "still_working"}, {"status": "done", "result": "answer"}]


async def test_too_slow_answer_times_out_and_is_cancelled():
    updates, task = await stream(1.0)
    assert updates == [{"status": "still_working"}, {"status": "timeout"}]
    await asyncio.sleep(0)
    assert task.cancelled()
