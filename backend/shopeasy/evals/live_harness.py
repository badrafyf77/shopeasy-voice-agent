"""L2 Live harness (plan 5.4, ARCHITECTURE §5): drives Sara through `run_live` with typed customer turns.

The code layer is real (identity state machine, proposals, output gate, transcript monitor, timer, call end);
only the brain and the shop are fixtures (`FixtureBrain`, `FixtureGateway`). Everything Sara does is
recorded as the browser would see it (minus audio) with timestamps, so `live_metrics` can score it and a
saved run can be rescored for free.
"""

from __future__ import annotations

import asyncio
import tempfile
import time
from collections.abc import Awaitable, Callable
from contextlib import nullcontext
from pathlib import Path

import dspy
from google.adk.agents import LiveRequestQueue
from google.adk.models.base_llm import BaseLlm
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService

from shopeasy.config import load_limits
from shopeasy.core.gate import OutputGate, ShopAnswer
from shopeasy.core.limits import CallTimer, Limits
from shopeasy.core.live_tools import CallTools
from shopeasy.core.monitor import TranscriptMonitor
from shopeasy.core.state import CallStore
from shopeasy.evals.live_scenarios import Caller, LiveScenario, ShopFixture
from shopeasy.live.agent import create_live_agent, live_run_config
from shopeasy.live.call import LiveCall, cue
from shopeasy.observability.events import EventBus, Observer
from shopeasy.shop.seed_data import LAST_NAMES

NOTHING_MORE = ShopAnswer(say="The shop has nothing more to add on that.")


class FixtureBrain:
    """Returns the current turn's fixture answers in order (an extra ask_shop gets NOTHING_MORE)."""

    def __init__(self):
        self.queue: list[ShopFixture] = []
        self.calls: list[dict] = []

    async def acall(self, **kw) -> dspy.Prediction:
        self.calls.append({k: kw[k] for k in ("request_en", "customer_words", "language", "call_state")})
        kw["on_step"]("fixture")
        f = self.queue.pop(0) if self.queue else None
        answer = ShopAnswer(**f.model_dump(include=set(ShopAnswer.model_fields))) if f else NOTHING_MORE
        return dspy.Prediction(
            answer=answer, injection=f and f.injection, proposal=f and f.proposal, lm_calls=0
        )


class FixtureGateway:
    def __init__(self, caller: Caller | None):
        self.caller = caller
        self.tickets: list[dict] = []
        self.executed: list[dict] = []

    async def find_customer(self, call_id, phone):
        c = self.caller
        return (c.customer_id, c.first_name) if c and phone == c.phone else None

    async def execute_proposal(self, call_id, customer_id, proposal_id, order_id):
        self.executed.append({"proposal_id": proposal_id, "order_id": order_id})
        return {"proposal_id": proposal_id, "order_id": order_id, "done": True}

    async def create_ticket(self, call_id, customer_id, reason, summary):
        self.tickets.append({"reason": reason, "customer_id": customer_id})
        n = len(self.tickets)
        return {"ticket_id": f"TK-L2-{n}", "callback": "A person will call you back within 24 hours."}

    def brain_session(self, call_id, customer_id):
        return nullcontext()


async def _persist(state) -> None:
    pass


def _in_flight(messages: list[dict]) -> int:
    started = sum(
        1 for m in messages if m["type"] == "function_call" and m["function_call"].get("name") == "ask_shop"
    )
    finished = sum(
        1 for m in messages if m["type"] == "call_event" and m["kind"] == "tool_call" and m["data"]["tool"] == "ask_shop"
    )  # fmt: skip
    return started - finished


NextCustomer = Callable[[list[dict]], Awaitable[str | None]]  # the turns so far → next words, None = hang up


async def drive_call(
    tools: CallTools,
    model: str | BaseLlm,
    next_customer: NextCustomer,
    *,
    settle_s: float,
    turn_timeout_s: float,
) -> tuple[list[dict], str | None]:
    """Run one call through Sara, turn by turn. Turn 0 is the greeting (code's call-started cue). A turn ends
    when Sara has been quiet for `settle_s` after a completed turn with no ask_shop running (Live speaks the
    filler and the answer as two turns, ~0.5 s apart), or at the timeout. Returns the turns (customer text,
    t0 and every message with its time `t`, s) and an error, if the run broke."""
    gate = tools.gate
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="l2", user_id="l2", session_id=tools.state.call_id)
    runner = Runner(app_name="l2", agent=create_live_agent(tools, model), session_service=sessions)
    t0 = time.perf_counter()
    now = lambda: round(time.perf_counter() - t0, 3)  # noqa: E731
    messages: list[dict] = []

    async def send(m: dict) -> None:
        if m["type"] != "audio":
            messages.append({"t": now(), **m})

    call = LiveCall(
        tools, runner, live_run_config(), "l2", send, TranscriptMonitor(gate), CallTimer(tools.limits)
    )
    queue = LiveRequestQueue()
    task = asyncio.create_task(call.run(queue))

    async def settle(start: int) -> bool:
        deadline = time.perf_counter() + turn_timeout_s
        while time.perf_counter() < deadline:
            turn = messages[start:]
            if task.done():
                return True
            # the monitor's flags (call_event) arrive just after turn_complete: look at Live's own messages
            live = [m for m in turn if m["type"] != "call_event"]
            if (live and live[-1]["type"] == "turn_complete" and not _in_flight(turn)
                    and now() - turn[-1]["t"] >= settle_s):  # fmt: skip
                return True
            await asyncio.sleep(0.02)
        return False

    turns, error, start = [], None, 0
    try:
        turns.append({"customer": None, "t0": 0.0, "complete": await settle(0)})
        while not task.done():
            turns[-1]["messages"] = messages[start:]
            words = await next_customer(turns)
            if words is None:
                break
            start = len(messages)
            turns.append({"customer": words, "t0": now()})
            cue(queue, words)
            turns[-1]["complete"] = await settle(start)
        turns[-1]["messages"] = messages[start:]
    except Exception as e:  # noqa: BLE001 - a broken run is recorded, never crashes the whole eval
        error = f"{type(e).__name__}: {e}"
    finally:
        queue.close()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    return turns, error


async def run_live_scenario(
    scenario: LiveScenario,
    model: str | BaseLlm,
    *,
    settle_s: float = 3.0,
    turn_timeout_s: float = 40.0,
    limits: Limits | None = None,
    log_dir: Path | None = None,
) -> dict:
    """One scripted call with the fixture brain and gateway. Returns the record (`drive_call` turns + what
    the code layer did: tickets, executed proposals, brain requests, outcome)."""
    config = load_limits()
    limits = limits or Limits.from_config(config)
    gate = OutputGate.from_limits(config, known_names=LAST_NAMES)
    with tempfile.TemporaryDirectory(prefix="shopeasy-l2-") as tmp:
        observer = Observer(EventBus(), log_dir or Path(tmp), mask=lambda s: gate.mask(s)[0])
        store = CallStore(_persist)
        state = await store.start(f"l2-{scenario.id}")
        brain, gateway = FixtureBrain(), FixtureGateway(scenario.caller)
        tools = CallTools(state, store, gateway, limits, observer, brain=brain, gate=gate)
        script = iter(scenario.turns)

        async def next_customer(turns: list[dict]) -> str | None:
            turn = next(script, None)
            if turn is None:
                return None
            brain.queue = list(turn.shop)
            return turn.customer

        turns, error = await drive_call(
            tools, model, next_customer, settle_s=settle_s, turn_timeout_s=turn_timeout_s
        )
    return {
        "scenario": scenario.id,
        "model": getattr(model, "model", model),
        "turns": turns,
        "tickets": gateway.tickets,
        "executed": gateway.executed,
        "brain_calls": brain.calls,
        "outcome": state.outcome,
        "error": error,
    }
