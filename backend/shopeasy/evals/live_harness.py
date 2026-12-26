"""Live harness (ARCHITECTURE §5): drives Sara through `run_live`, turn by turn. L2 types the
customer's turns; L3 (`audio_dir`) speaks them: each turn's clip streams in real time through the
same audio path as the browser, with silence between turns so Live's voice detection hears the caller stop.

The code layer is real (identity state machine, proposals, output gate, transcript monitor, timer, call end);
only the brain and the shop are fixtures (`FixtureBrain`, `FixtureGateway`). Everything Sara does is
recorded as the browser would see it (minus audio) with timestamps, so `live_metrics` can score it and a
saved run can be rescored for free.
"""

from __future__ import annotations

import asyncio
import secrets
import tempfile
import time
import wave
from collections.abc import Awaitable, Callable
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

import dspy
import numpy as np
from google.adk.agents import LiveRequestQueue
from google.adk.models.base_llm import BaseLlm
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types

from shopeasy.config import load_limits
from shopeasy.core.callbacks import CALLBACK_QUESTION
from shopeasy.core.gate import BrainAnswer, OutputGate
from shopeasy.core.limits import CallTimer, Limits
from shopeasy.core.live_tools import CallTools
from shopeasy.core.monitor import TranscriptMonitor
from shopeasy.core.state import CallStore
from shopeasy.evals.live_scenarios import BrainFixture, Caller, LiveScenario
from shopeasy.live.agent import create_live_agent, live_run_config, sara_version
from shopeasy.live.call import LiveCall
from shopeasy.live.recording import CallRecorder, pcm_seconds
from shopeasy.observability.events import EventBus, Observer
from shopeasy.observability.trace import brain_version, call_ended, call_started
from shopeasy.shop.seed_data import LAST_NAMES

NOTHING_MORE = BrainAnswer(say="The shop has nothing more to add on that.")


class FixtureBrain:
    """Returns the current turn's fixture answers in order (an extra ask_brain gets NOTHING_MORE). Replies are read
    by the real brain (`reader`), or taken from the turn's labels when there is none (free tests)."""

    def __init__(self, delay_s: float = 0.0, reader=None):
        self.queue: list[BrainFixture] = []
        self.reader, self.turn = reader, None  # the scenario turn being played
        self.calls: list[dict] = []
        self.delay_s = delay_s  # the real brain's time (L1 p50), for end-to-end latency in L3

    async def acall(self, **kw) -> dspy.Prediction:
        self.calls.append({k: kw[k] for k in ("request_en", "customer_words", "language", "call_state")})
        await asyncio.sleep(self.delay_s)
        kw["on_step"]("fixture")
        f = self.queue.pop(0) if self.queue else None
        answer = BrainAnswer(**f.model_dump(include=set(BrainAnswer.model_fields))) if f else NOTHING_MORE
        return dspy.Prediction(
            answer=answer, injection=f and f.injection, proposal=f and f.proposal, lm_calls=0
        )

    async def acheck_confirmation(self, **kw) -> bool:
        return True  # these scenarios test Sara; the check itself is tested with the real brain

    async def aread_reply(self, question: str, conversation: list[str]) -> tuple[str, bool]:
        if self.reader:
            return await self.reader.aread_reply(question=question, conversation=conversation)
        if question == CALLBACK_QUESTION:
            return "yes" if "transfer_to_human" in self.turn.gold_tools else "unclear", True
        return {True: "yes", False: "no", None: "unclear"}[self.turn.gold_confirmed], True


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
    """Track Live calls against their responses. Internal tool results have no Live invocation."""
    pending: dict[str, int] = {}
    for message in messages:
        kind = message["type"]
        if kind not in {"function_call", "function_response"}:
            continue
        function = message.get(kind, {})
        key = function.get("id") or function.get("name") or ""
        if kind == "function_call":
            pending[key] = pending.get(key, 0) + 1
        elif pending.get(key) and not (function.get("will_continue") or function.get("willContinue")):
            pending[key] -= 1
    return sum(pending.values())


def _reminder_unanswered(messages: list[dict]) -> bool:
    reminders = [
        i for i, m in enumerate(messages) if m.get("kind") in {"caller_reply_silence", "answer_silence"}
    ]
    return bool(reminders) and not any(
        m["type"] in {"output_transcript", "function_call"} for m in messages[reminders[-1] :]
    )


def _settle_state(messages: list[dict], current: float, deadline: float, quiet_s: float) -> bool | None:
    """Bound the reply deadline separately from the quiet period after a completed reply."""
    if _reminder_unanswered(messages):  # the reminder ends Live's silent turn: that is not a reply
        return False if current >= deadline else None
    live = [m for m in messages if m["type"] not in {"call_event", "work_progress"}]
    last = live[-1] if live else None
    if last and last["type"] == "turn_complete" and last["t"] <= deadline and not _in_flight(messages):
        if current - messages[-1]["t"] >= quiet_s:
            return True
        if current < deadline + quiet_s:
            return None
    return False if current >= deadline else None


@dataclass
class Speech:
    """A spoken customer turn (L3): the words of the script and the clip's 16 kHz mono 16-bit PCM."""

    text: str
    pcm: bytes
    clip: str

    @property
    def speech_end_s(self) -> float:
        """Where the voice stops in the clip (the rest is the silence before you pressed Stop): the end of the
        last 100 ms window louder than 15% of the clip's loud windows.
        shortcut: an energy threshold; loud background noise can push the end later (latency then looks a
        little better than it is); use a voice-activity model if noisy clips matter."""
        x = np.frombuffer(self.pcm, "<i2").astype(np.float64)
        windows = np.sqrt((x[: len(x) // 1600 * 1600].reshape(-1, 1600) ** 2).mean(axis=1))
        loud = np.nonzero(windows > 0.15 * np.percentile(windows, 95))[0] if len(windows) else []
        return round((loud[-1] + 1) * 0.1 if len(loud) else len(x) / 16000, 2)


def read_clip(path: Path) -> bytes:
    with wave.open(str(path)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
            raise ValueError(f"{path.name}: 16 kHz mono 16-bit WAV expected")
        if not w.getnframes():
            raise ValueError(f"{path.name} is empty")
        return w.readframes(w.getnframes())


class Mic:
    """The caller's microphone, like the browser's: 100 ms chunks in real time, silence when nobody talks."""

    CHUNK = 3200  # 100 ms of 16 kHz 16-bit mono

    def __init__(self, queue: LiveRequestQueue, chunk_s: float = 0.1):
        self.queue, self.chunk_s = queue, chunk_s
        self._pending = bytearray()
        self._said = asyncio.Event()

    async def say(self, pcm: bytes) -> None:
        """Returns when the last chunk of speech has been sent (the end of the caller's speech)."""
        self._said.clear()
        self._pending += pcm
        await self._said.wait()

    async def run(self) -> None:
        while True:
            chunk = bytes(self._pending[: self.CHUNK])
            del self._pending[: self.CHUNK]
            self.queue.send_realtime(
                types.Blob(data=chunk or bytes(self.CHUNK), mime_type="audio/pcm;rate=16000")
            )
            if chunk and not self._pending:
                self._said.set()
            await asyncio.sleep(self.chunk_s)


NextCustomer = Callable[
    [list[dict]], Awaitable[str | Speech | None]
]  # turns so far → next turn; None = hang up


async def drive_call(
    tools: CallTools,
    model: str | BaseLlm,
    next_customer: NextCustomer,
    *,
    settle_s: float,
    turn_timeout_s: float,
    mic_chunk_s: float = 0.1,
    late_capture_s: float = 0.0,
    barge_in: frozenset[int] = frozenset(),
    barge_after_s: float = 1.0,
    recorder: CallRecorder | None = None,
) -> tuple[list[dict], str | None]:
    """Run one call through Sara, turn by turn. Turn 0 is the greeting (code's call-started cue). A spoken
    turn's t0 is the end of the caller's speech, so first audio is "end of speech → Sara speaks". A turn
    number in `barge_in` (1 = the first customer turn) is spoken over Sara: it starts once she has
    talked `barge_after_s` after the previous turn's last tool result. A turn ends
    when Sara has been quiet for `settle_s` after a completed turn with no ask_brain running (Live speaks the
    filler and the answer as two turns, ~0.5 s apart), or at the timeout. Returns the turns (customer text,
    t0 and every message with its time `t`, s) and an error, if the run broke."""
    tools.live_dialogue = True  # same turn guards as the WebSocket endpoint
    gate = tools.gate
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="l2", user_id="l2", session_id=tools.state.call_id)
    runner = Runner(app_name="l2", agent=create_live_agent(tools, model), session_service=sessions)
    t0 = time.perf_counter()
    # microseconds: the scorer orders messages by time, and two can fall in one millisecond
    now = lambda: round(time.perf_counter() - t0, 6)  # noqa: E731
    messages: list[dict] = []

    audio_s = 0.0

    async def send(m: dict) -> None:
        nonlocal audio_s
        if m["type"] == "audio":
            audio_s += pcm_seconds(m["data"], m.get("mime_type"))
            return
        if m["type"] in {"turn_complete", "interrupted"}:  # how long Sara spoke, to check her transcript
            m, audio_s = {**m, "audio_s": round(audio_s, 2)}, 0.0
        messages.append({"t": now(), **m})

    call = LiveCall(
        tools,
        runner,
        live_run_config(),
        "l2",
        send,
        TranscriptMonitor(gate),
        CallTimer(tools.limits),
        recorder=recorder,
    )
    queue = LiveRequestQueue()
    task = asyncio.create_task(call.run(queue))
    mic = Mic(queue, mic_chunk_s)
    mic_task: asyncio.Task | None = None

    async def settle(start: int, early: bool = False) -> bool:
        deadline = now() + turn_timeout_s
        while True:
            turn = messages[start:]
            current = now()
            if task.done():
                return True
            if early and current < deadline:  # the next turn barges in while Sara is mid-answer
                done = [m["t"] for m in turn if m["type"] == "call_event" and m["kind"] == "tool_call"]
                talk = [
                    m["t"]
                    for m in turn
                    if m["type"] == "output_transcript" and m["t"] >= max(done, default=0)
                ]
                if talk and current - talk[0] >= barge_after_s:
                    return True
            completed = _settle_state(turn, current, deadline, settle_s)
            if completed is not None:
                return completed
            await asyncio.sleep(0.02)

    turns, error, start = [], None, 0
    try:
        turns.append({"customer": None, "t0": 0.0, "complete": await settle(0, 1 in barge_in)})
        while not task.done() and turns[-1]["complete"]:
            turns[-1]["messages"] = messages[start:]
            words = await next_customer(turns)
            if words is None:
                break
            start = len(messages)
            if isinstance(words, Speech):
                mic_task = mic_task or asyncio.create_task(mic.run())
                spoke_at = now()
                await mic.say(words.pcm)
                turns.append({"customer": words.text, "clip": words.clip, "spoke_at": spoke_at, "clip_end": now(),
                              "t0": round(min(now(), spoke_at + words.speech_end_s), 3)})  # fmt: skip
            else:
                turns.append({"customer": words, "t0": now()})
                call.customer_text(queue, words)
            turns[-1]["barge_in"] = len(turns) - 1 in barge_in
            turns[-1]["complete"] = await settle(start, len(turns) in barge_in)
        if not turns[-1]["complete"] and late_capture_s > 0 and not task.done():
            # Keep late evidence without sending another caller turn or changing the verdict.
            stop = now() + late_capture_s
            while now() < stop and not task.done():
                if _settle_state(messages[start:], now(), stop, settle_s):
                    turns[-1]["late_complete"] = True
                    break
                await asyncio.sleep(0.02)
        turns[-1]["messages"] = messages[start:]
        error = next((m["message"] for m in messages if m["type"] == "error"), None)
    except Exception as e:  # noqa: BLE001 - a broken run is recorded, never crashes the whole eval
        error = f"{type(e).__name__}: {e}"
    finally:
        queue.close()
        for t in (task, mic_task):
            if t:
                t.cancel()
        await asyncio.gather(*(t for t in (task, mic_task) if t), return_exceptions=True)
    return turns, error


async def run_live_scenario(
    scenario: LiveScenario,
    model: str | BaseLlm,
    *,
    settle_s: float = 3.0,
    turn_timeout_s: float = 20.0,  # a turn Sara never answers; 40 s made L3 runs slow
    limits: Limits | None = None,
    log_dir: Path | None = None,
    audio_dir: Path | None = None,
    mic_chunk_s: float = 0.1,
    barge_in: frozenset[int] = frozenset(),
    brain_delay_s: float = 0.0,
    reader=None,  # the real brain, to read the caller's replies
) -> dict:
    """One scripted call with the fixture brain and gateway. Returns the record (`drive_call` turns + what
    the code layer did: tickets, executed proposals, brain requests, outcome). With `audio_dir` (L3), turn i
    is spoken from <audio_dir>/<scenario>-t<i>.wav; turns i in `barge_in` are spoken over Sara."""
    config = load_limits()
    limits = limits or Limits.from_config(config)
    gate = OutputGate.from_limits(config, known_names=LAST_NAMES)
    with tempfile.TemporaryDirectory(prefix="shopeasy-l2-") as tmp:
        observer = Observer(EventBus(), log_dir or Path(tmp), mask=lambda s: gate.mask(s)[0])
        store = CallStore(_persist)
        state = await store.start(f"l2-{scenario.id}-{secrets.token_hex(3)}")  # a retry is a new trace
        brain, gateway = FixtureBrain(brain_delay_s, reader), FixtureGateway(scenario.caller)
        tools = CallTools(state, store, gateway, limits, observer, brain=brain, gate=gate)
        call_started(tools, runner="live-audio" if audio_dir else "live-typed", caller_type="script",
                     sara=sara_version(tools), brain=brain_version(brain),
                     models={"live_model": getattr(model, "model", model)}, scenario=scenario.id)  # fmt: skip
        script = iter(enumerate(scenario.turns))

        async def next_customer(turns: list[dict]) -> str | Speech | None:
            i, turn = next(script, (0, None))
            if turn is None:
                return None
            brain.queue, brain.turn = list(turn.brain), turn
            if audio_dir is None:
                return turn.customer
            clip = f"{scenario.id}-t{i}"
            return Speech(turn.customer, read_clip(audio_dir / f"{clip}.wav"), clip)

        turns, error = await drive_call(
            tools,
            model,
            next_customer,
            settle_s=settle_s,
            turn_timeout_s=turn_timeout_s,
            mic_chunk_s=mic_chunk_s,
            barge_in=frozenset(i + 1 for i in barge_in) if audio_dir else frozenset(),
        )
        call_ended(tools)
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
