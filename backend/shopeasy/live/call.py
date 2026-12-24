"""One voice call (ARCHITECTURE §3–4): ADK `run_live` events → browser messages, the transcript monitor on
Sara's speech, the call timer, the code layer's events relayed to the browser, and calls ended by code.

The call ends when the browser closes it, at the time limit (a `call_time_limit` ticket, then close), or
after the injection limit: Sara gets to say goodbye (the turn after the flag), with a grace timeout.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import logging
import re
import time
from collections.abc import Awaitable, Callable

from google.adk.agents import LiveRequestQueue
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.genai import types

from shopeasy.core.gate import MA_PHONE
from shopeasy.core.identity import is_identity_question
from shopeasy.core.limits import CallTimer
from shopeasy.core.live_tools import CallTools
from shopeasy.core.monitor import TranscriptMonitor
from shopeasy.live.agent import (
    CORRECTION_CUE,
    GREETING_CUE,
    GREETING_TEXT,
    RESUME_ACTION_CONFIRMATION_CUE,
    RESUME_ANSWER_CUE,
    RESUME_CALLBACK_CUE,
    RESUME_CALLER_CUE,
    RESUME_LOOKUP_CUE,
    RESUME_SENTENCE_CUE,
    TIME_WARNING_CUE,
    callback_offer_instruction,
    callback_reply_instruction,
)
from shopeasy.live.events import event_to_browser_messages
from shopeasy.live.greeting import MIME, greeting_audio
from shopeasy.live.recording import CallRecorder, cut_line, pcm_seconds
from shopeasy.observability.trace import TRACE_ONLY

log = logging.getLogger(__name__)
Send = Callable[[dict], Awaitable[None]]
ANSWER_SILENCE_S = 4.0
CALLER_REPLY_SILENCE_S = 5.0  # 747 saved replies: 99% start within 1.6 s, the slowest within 5
PHONE_TAIL_S = 1.5  # speech after the name question's text: at most 1.2 s in 12 calls; a number takes longer
PROGRESS_STAGES = {
    "orders": "order",
    "returns_refunds": "return_or_refund",
    "faq": "policy",
    "catalog": "product",
    "refund_reviewer": "refund",
    "supervisor_retry": "delayed",
    "fallback": "delayed",
}
# Live sometimes puts its reasoning in the transcript, unspoken, as one large chunk with line breaks or markup. In
# ~58,800 saved chunks speech arrives in pieces under 60 characters, and only the 7 leaks match both conditions.
LEAK_MIN_CHARS = 80
_LEAK_MARKUP = re.compile(r"[\n`*<>]")
_TAG = re.compile(r"</?[a-zA-Z][^<>]{0,60}>")  # <mrk segid="1">, <no_speech>: 8 of 14,256 saved replies
_DEVANAGARI = re.compile(r"[\u0900-\u097f]")
_ACTION_CONFIRMATION_QUESTION = re.compile(
    r"[?؟]|\b(?:shall i|should i|do you want me to|voulez-vous|souhaitez-vous|واش)\b",
    re.IGNORECASE,
)


def cue(queue: LiveRequestQueue, text: str) -> None:
    """A note from code to Sara (call started, time warning), sent as a user turn."""
    queue.send_content(types.Content(role="user", parts=[types.Part(text=text)]))


def _letters(text: str) -> str:
    return "".join(ch for ch in text if ch.isalnum())


def _echo(heard: str, sara: str) -> bool:
    """The caller's transcript is a long piece of Sara's last line (compared without spaces and punctuation).
    A caller's short reply ("نعم", an order number) is never treated as an echo."""
    h = _letters(heard)
    return len(h) >= 15 and h in _letters(sara)


class LiveCall:
    def __init__(
        self,
        tools: CallTools,
        runner: Runner,
        run_config: RunConfig,
        user_id: str,
        send: Send,
        monitor: TranscriptMonitor,
        timer: CallTimer,
        *,
        tick_s: float = 1.0,
        goodbye_grace_s: float = 10.0,
        correct_hard_flags: bool = False,
        fallback_runner: Runner | None = None,
        recorder: CallRecorder | None = None,
        recorded_greeting: bool = False,
    ):
        self.tools, self.runner, self.run_config, self.user_id = tools, runner, run_config, user_id
        self._send, self.monitor, self.timer = send, monitor, timer
        self._sent_turn_audio = False
        self.tick_s, self.grace_s = tick_s, goodbye_grace_s
        self.fallback_runner = fallback_runner  # the fallback Live model (decision 0005)
        self._ending: str | None = None
        self._ending_at = 0.0
        self._spoke_since_ending = False
        self._queue: LiveRequestQueue | None = None
        self._answer_reminder: asyncio.TimerHandle | None = None
        self._reminded_turn: int | None = None
        self._callback_recovery: tuple[int, dict] | None = None
        self._callback_recovery_turn: int | None = None
        self._delivery_offer_result_turn: int | None = None
        # experimental (settings.monitor_correction): audio cannot be un-said, but Sara can take it back;
        # capped so a model that keeps leaking cannot loop on corrections
        self._corrections_left = 2 if correct_hard_flags else 0
        self._corrected_this_turn = False
        self._last_caller: str | None = None  # the caller's last finished turn, and whether Sara spoke since
        self._sara_since_caller = False
        self.recorder = recorder  # the call's audio; None: not recorded
        self.recorded_greeting = recorded_greeting
        self._greeting_until = 0.0
        self._first_caller_frame = False
        self._served: str | None = None  # the Live model version the provider served
        self._sara_audio_s, self._sara_words = 0.0, 0  # this Sara turn (demo note #4)
        self._line_from = self._line_to = 0.0  # when the first and last words of her current line arrived
        self._resumed_turn: int | None = None  # the caller turn whose cut sentence she was asked to finish
        self._sara_turns = 0
        self._last_sara = ""  # Sara's last finished line, and whether this turn answers an echo of it
        self._echo_turn = False
        self._wait_turn = False  # this Sara turn began while the brain worked: muted to its end
        # G4: Sara's audio is held until her text starts; a turn with no text at all is never played
        self._held: list[dict] = []
        self._phone_reply: list[dict] = []
        self._phone_text = ""  # the reply's text so far
        self._phone_tail: float | None = None  # seconds of speech since its last text; None: still held
        self._phone_retry_turn = -1
        self._action_confirmation_turn = -1
        self._action_confirmation_id: str | None = None
        self._action_reply = ""
        self._turn_text, self._audio_at, self._held_s = False, 0.0, None
        self._leaks: list[str] = []  # this Sara turn's leaked reasoning, also cut from the finished text

    async def send(self, message: dict) -> None:
        await self._send(message)
        if message["type"] == "audio":
            if not self._sent_turn_audio:
                self._sent_turn_audio = True
                if self.tools.trace_turn:
                    self.tools._emit("reply_audio_sent", {"origin_turn": self.tools.trace_turn})
        elif message["type"] in ("turn_complete", "interrupted"):
            self._sent_turn_audio = False
        elif message["type"] == "work_progress" and message["phase"] == "start":
            self.tools._emit("lookup_progress_sent", {"request_id": message["request_id"]})

    @property
    def call_id(self) -> str:
        return self.tools.state.call_id

    async def run(self, queue: LiveRequestQueue) -> str | None:
        """Runs until run_live stops or code ends the call; returns the end reason (None: not ended by code)."""
        self._queue = queue
        if self.recorded_greeting and (audio := greeting_audio()):
            await self._play_greeting(audio)
        else:
            cue(queue, GREETING_CUE)
        workers = [
            asyncio.create_task(self._downstream(queue)),
            asyncio.create_task(self._ticks(queue)),
            asyncio.create_task(self._relay_events()),
        ]
        try:
            done, _ = await asyncio.wait(workers, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            self._cancel_answer_reminder()
            self.tools.drop_early_lookup()
            for task in workers:
                task.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
        if self._ending:
            await self.send({"type": "call_ended", "reason": self._ending})
        return self._ending

    async def _play_greeting(self, audio: str) -> None:
        """Send the approved opening as one clip and one complete caption."""
        self._greeting_until = time.monotonic() + pcm_seconds(audio, MIME)
        self.tools._emit(
            "greeting_sent", {"asset_hash": hashlib.sha256(base64.b64decode(audio)).hexdigest()[:12]}
        )
        for message in (
            {"type": "output_transcript", "text": GREETING_TEXT, "partial": False},
            {"type": "audio", "data": audio, "mime_type": MIME},
            {"type": "turn_complete"},
        ):
            self._on_message(message)
            message.pop("flush", None)
            await self.send(message)

    async def interrupt_greeting(self) -> None:
        if time.monotonic() >= self._greeting_until:
            return
        self._greeting_until = 0.0
        self.tools.greeting_cut = True
        self.tools._emit("greeting_interrupted", {})
        if self.recorder:
            self.recorder.interrupted()
        await self.send({"type": "interrupted"})

    def caller_audio(self, pcm: bytes) -> None:
        if not self._first_caller_frame:
            self._first_caller_frame = True
            self.tools._emit(
                "caller_audio_started", {"during_greeting": time.monotonic() < self._greeting_until}
            )
        if self.recorder:
            self.recorder.caller(pcm)

    def customer_text(self, queue: LiveRequestQueue, text: str) -> None:
        """The customer typed something: it counts as their answer (decision 0004), then goes to Sara."""
        self.customer_typed(text)
        cue(queue, text)

    def customer_typed(self, text: str) -> None:
        self.tools.interrupt_lookup()
        self._phone_reply.clear()
        self._cancel_answer_reminder()
        self.tools.note_customer_turn(text)
        self._transcript("customer", text)
        self._last_caller, self._sara_since_caller = text.strip(), False
        self._arm_caller_reply(text)

    def _transcript(self, role: str, text: str, repeated: bool = False) -> None:
        """Finished turns go to the call log, PII-masked by the observer and kept 30 days (ARCHITECTURE §8)."""
        self.tools._emit(
            "transcript", {"role": role, "text": text} | ({"repeated": True} if repeated else {})
        )

    def _end(self, reason: str) -> None:
        if not self._ending:
            self._ending, self._ending_at = reason, time.monotonic()

    def _flag(self, flags) -> None:
        for f in flags:  # the kind only: the detail may be PII
            self.tools._emit("transcript_flag", {"kind": f.kind, "hard": f.hard}, security=f.hard)
        hard = [f for f in flags if f.hard]
        if hard and self._corrections_left and not self._corrected_this_turn and self._queue is not None:
            self._corrections_left -= 1
            self._corrected_this_turn = True
            pii = any(f.kind.startswith("pii:") for f in hard)
            cue(self._queue, CORRECTION_CUE.format(what="personal data" if pii else "a competitor's name"))
            self.tools._emit("limit", {"kind": "correction_cue"}, security=True)

    async def _downstream(self, queue: LiveRequestQueue) -> None:
        """Runs the Live session. If the main model fails before the call has started (no event yet: model
        unavailable, quota), the call switches once to the fallback model; later failures go to the browser
        (GoAway is handled by session resumption, decision 0004)."""
        runners = [r for r in (self.runner, self.fallback_runner) if r is not None]
        for i, runner in enumerate(runners):
            started = False
            try:
                async with contextlib.aclosing(
                    runner.run_live(
                        user_id=self.user_id,
                        session_id=self.call_id,
                        live_request_queue=queue,
                        run_config=self.run_config,
                    )
                ) as events:
                    async for event in events:
                        started = True
                        if self._served is None and (served := getattr(event, "model_version", None)):
                            self._served = served
                            self.tools._emit("live_served", {"model_version": served})
                        for message in event_to_browser_messages(event):
                            if await self._recover_callback_reply(queue, message):
                                continue
                            for ready in self._screen_phone_reply(queue, message):
                                if await self._publish_message(ready):
                                    return
                return
            except Exception as exc:  # noqa: BLE001 - surface model/session failures to the browser
                if not started and i + 1 < len(runners):
                    log.warning("Live model failed before the call started for %s; using the fallback model",
                                self.call_id, exc_info=True)  # fmt: skip
                    self.tools._emit("live_fallback", {"error": type(exc).__name__})
                    # shortcut: the greeting cue is still queued when the connection itself failed (the usual
                    # case); a failure after connecting but before any event would lose it (no greeting)
                    continue
                log.exception("Live session failed for %s", self.call_id)
                await self.send({"type": "error", "message": f"Live session failed: {type(exc).__name__}"})
                return

    async def _publish_message(self, message: dict) -> bool:
        if message["type"] in {"audio", "output_transcript", "text", "turn_complete"}:
            await self.tools.recover_identity_refusal()
        stop = self._on_message(message)
        if message["type"] == "input_transcript":
            await self.interrupt_greeting()
        if message.pop("flush", False):
            for held in self._held:
                await self.send(held)
            self._held = []
        if not message.pop("held", False):
            await self.send(message)
        return stop

    def _screen_phone_reply(self, queue: LiveRequestQueue, message: dict) -> list[dict]:
        """Hold the reply to a supplied phone number until its transcript can be checked: the complete name
        question, or else the whole turn. After the question, a digit or speech without text is held again."""
        kind = message["type"]
        if kind in {"input_transcript", "interrupted", "error"}:
            self._phone_reply.clear()
            self._phone_text, self._phone_tail = "", None
        if (
            kind in {"audio", "text", "output_transcript"}
            and not (self._echo_turn or self._wait_turn or self.tools.waiting)
            and self._last_caller
            and re.search(MA_PHONE, self._last_caller)
        ):
            if kind == "audio":
                if self._phone_tail is not None:
                    self._phone_tail += pcm_seconds(message["data"], message.get("mime_type"))
                    if self._phone_tail <= PHONE_TAIL_S and not self._phone_reply:
                        return [message]
                self._phone_reply.append(message)
                return []
            self._phone_reply.append(message)
            self._phone_text += message["text"] if message.get("partial") else ""
            first_name = self.tools.state.identity.candidate_first_name
            if any(c.isdigit() for c in self._phone_text + message["text"]) or not (
                self._phone_tail is not None or is_identity_question(self._phone_text, first_name)
            ):
                return []
            reply, self._phone_reply, self._phone_tail = self._phone_reply, [], 0.0
            return reply
        if kind == "turn_complete":
            self._phone_text, self._phone_tail = "", None
        if kind == "turn_complete" and self._phone_reply:
            reply, self._phone_reply = self._phone_reply, []
            final = [
                m["text"]
                for m in reply
                if m["type"] in {"text", "output_transcript"} and not m.get("partial")
            ]
            partial = "".join(
                m["text"] for m in reply if m["type"] == "output_transcript" and m.get("partial")
            )
            if re.search(MA_PHONE, " ".join(final)) or re.search(MA_PHONE, partial):
                self.tools._emit("transcript_flag", {"kind": "pii:MA_PHONE", "hard": True}, security=True)
                if self._phone_retry_turn != self.tools.trace_turn:
                    self._phone_retry_turn = self.tools.trace_turn
                    cue(
                        queue,
                        "(Internal reminder. Repeat your answer in the caller's language with no phone number.)",
                    )
                return [message]
            return [*reply, message]
        return [message]

    async def _recover_callback_reply(self, queue: LiveRequestQueue, message: dict) -> bool:
        """If Sara skips the tool after clear callback consent, get a receipt before she speaks."""
        kind = message["type"]
        turn = self.tools.trace_turn
        speech = kind in {"audio", "output_transcript", "text"}
        if (
            (speech or kind == "turn_complete")
            and self._callback_recovery is None
            and not self._ending
            and self._callback_recovery_turn != turn
        ):
            result = None
            if not self.tools.state.ticket_id:
                result = await self.tools.recover_accepted_callback()
            if result is None:
                result = await self.tools.delivery_callback_status_for_reply()
            if result is not None:
                self._callback_recovery_turn = turn
                if turn != self.tools.trace_turn:
                    return speech
                self._callback_recovery = (turn, result)
        if self._callback_recovery:
            origin, result = self._callback_recovery
            response = message.get("function_response", {})
            receipt = response.get("response") or {}
            if (
                response.get("name") == "transfer_to_human"
                and receipt.get("status") == "ticket_created"
                and receipt.get("ticket_id") == result.get("ticket_id")
            ):
                self._callback_recovery = None
                return False
            if origin != turn or kind in {"input_transcript", "interrupted", "error"}:
                self._callback_recovery = None
            elif kind == "turn_complete":
                self._callback_recovery = None
                cue(
                    queue,
                    "(Internal result. "
                    + callback_reply_instruction(result, self.tools.state.language)
                    + " Answer any separate shop question the caller asked, using the verified result or "
                    "checking it if needed. A ticket does not guarantee an explanation, a pickup, "
                    "an immediate transfer, or any other action.)",
                )
            elif speech:
                return True
        return False

    def _arm_caller_reply(self, text: str) -> None:
        if self._queue is None or not text.strip():
            return
        self._answer_reminder = asyncio.get_running_loop().call_later(
            CALLER_REPLY_SILENCE_S, self._resume_caller_reply, self.tools.trace_turn
        )

    def _strip_leak(self, message: dict) -> bool:
        """Remove leaked reasoning from Sara's transcript; True when nothing she said is left in the message."""
        text = message["text"]
        if message["partial"]:
            if len(text) < LEAK_MIN_CHARS or not _LEAK_MARKUP.search(text):
                message["text"] = _TAG.sub("", text)  # the words stay: the monitor must still read them
                return bool(text.strip()) and not message["text"].strip()
            self._leaks.append(text)
            self.tools._emit("transcript_flag", {"kind": "reasoning_leak", "hard": False})
            message["text"] = ""
            return True
        leaks, self._leaks = self._leaks, []
        for leak in leaks:
            text = text.replace(leak, "")
        message["text"] = _TAG.sub("", text)
        return (bool(leaks) or message["text"] != text) and not message["text"].strip()

    def _resume_caller_reply(self, turn: int) -> None:
        self._answer_reminder = None
        if self._ending or self._queue is None or self.tools.trace_turn != turn or self.tools.waiting:
            return
        self.tools._emit("caller_reply_silence", {"origin_turn": turn, "seconds": CALLER_REPLY_SILENCE_S})
        cue(self._queue, RESUME_CALLER_CUE)

    def _cancel_answer_reminder(self) -> None:
        if self._answer_reminder:
            self._answer_reminder.cancel()
            self._answer_reminder = None

    def _resume_answer(self, turn: int, callback: bool) -> None:
        self._answer_reminder = None
        if self._ending or self._queue is None or self.tools.trace_turn != turn or self.tools.waiting:
            return
        self._reminded_turn = turn
        self.tools._emit(
            "answer_silence", {"origin_turn": turn, "callback": callback, "seconds": ANSWER_SILENCE_S}
        )
        reminder = (
            RESUME_CALLBACK_CUE + callback_offer_instruction(self.tools.state.language)
            if callback
            else RESUME_ANSWER_CUE
        )
        cue(self._queue, reminder)

    def _on_message(self, message: dict) -> bool:
        """Monitor Sara's speech; True when a code-ended call has had its goodbye turn."""
        kind = message["type"]
        if kind in {
            "audio",
            "input_transcript",
            "output_transcript",
            "interrupted",
            "function_call",
            "function_response",
            "error",
        }:
            self._cancel_answer_reminder()
        if kind == "function_response":
            response = message["function_response"]
            result = response.get("response") or {}
            callback = result.get("next_action") == "offer_callback"
            if (
                response.get("name") == "ask_brain"
                and callback
                and result.get("handoff_reason") == "delivery_problem"
            ):
                self._delivery_offer_result_turn = self.tools.trace_turn
            if result.get("confirmation_type") and self._queue:
                self._action_confirmation_turn = self.tools.trace_turn
                self._action_confirmation_id = result.get("proposal_id")
                self._action_reply = ""
                self._answer_reminder = asyncio.get_running_loop().call_later(
                    ANSWER_SILENCE_S, self._resume_action_confirmation, self.tools.trace_turn
                )
            if (
                response.get("name") == "ask_brain"
                and (
                    callback
                    or (
                        result.get("status") == "answered"
                        and not result.get("next_action")
                        and not result.get("end_call")
                        and not result.get("callback_already_arranged")
                    )
                )
                and self._reminded_turn != self.tools.trace_turn
            ):
                self._answer_reminder = asyncio.get_running_loop().call_later(
                    ANSWER_SILENCE_S, self._resume_answer, self.tools.trace_turn, callback
                )
        if kind in ("input_transcript", "output_transcript"):  # Live's raw messages, for the trace (12.1)
            self.tools._emit("live_transcript", {"dir": "in" if kind == "input_transcript" else "out",
                                                 "text": message["text"], "partial": message["partial"]})  # fmt: skip
        if kind == "output_transcript" and self._strip_leak(message):
            message["type"], message["muted"] = "muted", kind
            return False
        if kind == "input_transcript" and _echo(message["text"], self._last_sara):
            # G4 (2026-12-09): the caller was silent and Live transcribed Sara's previous sentence as theirs, then
            # Sara answered it. Not the caller's words: hidden, kept out of their turns, and Sara's reply muted.
            message["type"] = "echo_transcript"
            if not self._echo_turn:
                self.tools._emit("transcript_flag", {"kind": "echo_of_sara", "hard": False})
            self._echo_turn = True
            return False
        if (self._echo_turn or self._wait_turn or self.tools.waiting) and kind in (
            "audio",
            "output_transcript",
            "text",
        ):
            # nothing for the browser to play or show: an answer to an echo, or Sara talking while the brain
            # works. The browser shows progress while Sara stays silent.
            # A filler begun during the wait stays muted when the answer lands mid-sentence (replay 2026-12-09).
            self._wait_turn = self._wait_turn or self.tools.waiting
            message["type"], message["muted"] = "muted", kind
            message.pop("data", None)
            return False
        if kind == "audio":
            seconds = pcm_seconds(message["data"], message.get("mime_type"))
            self._sara_audio_s += seconds
            if self.recorder:  # shortcut: a dropped turn stays in the recording, to review what Live produced
                self.recorder.sara(message["data"], message.get("mime_type"))
            if not self._turn_text:
                # G4 (2026-12-09): twice Sara's voice repeated the caller's words, with no transcript at all (the
                # only 2 of 128 Sara turns with audio and no text). Held until her text starts; a turn that ends
                # with no text is dropped.
                if not self._held:
                    self._audio_at = time.monotonic()
                message["held"] = True
                self._held.append(message)
                return False
        if kind in ("output_transcript", "text") and not self._turn_text:
            self._turn_text, message["flush"] = True, True
            if self._held:
                self._held_s = round(time.monotonic() - self._audio_at, 3)
        if kind == "interrupted":
            self.tools.interrupt_lookup()
            if self.recorder:
                self.recorder.interrupted()
        if kind == "input_transcript" and not message["partial"]:  # a spoken customer turn, transcribed
            self.tools.note_customer_turn(message["text"])
            if _DEVANAGARI.search(message["text"]):
                # The supported languages use Arabic or Latin script. Keep Gemini's raw evidence in the trace.
                message["uncertain"] = True
                self.tools._emit("transcript_flag", {"kind": "unexpected_input_script", "hard": False})
            # Live sometimes sends the caller's previous turn again for a new one (seen
            # 2026-12-08): Sara heard the new words, only the transcript is stale. Text alone cannot tell it
            # from a real repeat, so the line is marked, not dropped.
            repeated = message["text"].strip() == self._last_caller and self._sara_since_caller
            if repeated:
                message["repeated"] = True
                self.tools._emit("transcript_flag", {"kind": "repeated_input", "hard": False})
            self._transcript("customer", message["text"], repeated=repeated)
            self._last_caller, self._sara_since_caller = message["text"].strip(), False
            self._arm_caller_reply(message["text"])
        if kind == "output_transcript" and not message["partial"]:
            self._last_sara = message["text"]
            self._transcript("sara", message["text"])
            self.tools.note_sara(message["text"])
            self._sara_since_caller = True
            self._sara_words += len(message["text"].split())
            if self._action_confirmation_turn == self.tools.trace_turn:
                self._action_reply += " " + message["text"]
        if kind == "output_transcript" and message["partial"]:  # chunks; the finished text repeats them
            self._line_to = time.monotonic()
            self._line_from = self._line_from or self._line_to
            self._flag(self.monitor.feed(message["text"]))
            self._spoke_since_ending = bool(self._ending)
        elif kind in ("turn_complete", "interrupted"):
            cut = kind == "turn_complete" and self._stopped_mid_sentence()
            self._line_from = 0.0
            if self._action_confirmation_turn == self.tools.trace_turn:
                if kind == "interrupted" or _ACTION_CONFIRMATION_QUESTION.search(self._action_reply):
                    self._action_confirmation_turn = -1
                elif self._action_reply:
                    cut = False  # this reminder already asks for what is missing
                    self._resume_action_confirmation(self.tools.trace_turn)
            if (
                kind == "turn_complete"
                and self._delivery_offer_result_turn == self.tools.trace_turn
                and self._reminded_turn != self.tools.trace_turn
                and self.tools.delivery_callback_offer_missing()
            ):
                cut = False
                self._cancel_answer_reminder()
                self._resume_answer(self.tools.trace_turn, callback=True)
            if (
                kind == "turn_complete"
                and self._queue
                and not self._ending
                and self.tools.resume_introduced_lookup()
            ):
                # This cue never calls note_customer_turn or grants consent.
                cut = False
                cue(self._queue, RESUME_LOOKUP_CUE)
            if cut and self._queue and not self._ending and self._resumed_turn != self.tools.trace_turn:
                self._resumed_turn = self.tools.trace_turn  # once per caller turn
                self.tools._emit("sentence_resumed", {"origin_turn": self.tools.trace_turn})
                cue(self._queue, RESUME_SENTENCE_CUE)
            self._echo_turn = self._wait_turn = False
            self._sara_turn(interrupted=kind == "interrupted", dropped=bool(self._held))
            self._held, self._turn_text, self._held_s = [], False, None
            self._leaks = []
            self._flag(self.monitor.end_turn())
            self._corrected_this_turn = False
            if self._ending and self._spoke_since_ending:
                return True
        if self.tools.state.outcome == "ended_injection":
            self._end("injection_limit")
        return False

    def _stopped_mid_sentence(self) -> bool:
        """Live ended its turn inside a sentence (gate 2026-12-23: "You will receive the 329 DH"). A muted turn, a
        running lookup, or a transcript that is only shorter than the speech does not count."""
        if not (self._sara_audio_s and self._line_from and self._turn_text) or self.tools.waiting:
            return False
        if self._echo_turn or self._wait_turn:
            return False
        tail = self._line_from + self._sara_audio_s - self._line_to
        return cut_line(self._last_sara, tail) == "cut"

    def _resume_action_confirmation(self, turn: int) -> None:
        self._cancel_answer_reminder()
        if (
            self._queue is not None
            and not self._ending
            and turn == self.tools.trace_turn == self._action_confirmation_turn
            and self._action_confirmation_id in self.tools.state.open_proposals
        ):
            self._action_confirmation_turn = -1
            cue(self._queue, RESUME_ACTION_CONFIRMATION_CUE)

    def _sara_turn(self, interrupted: bool, dropped: bool = False) -> None:
        """Sara's audio length next to her word count (demo note #4): what you hear and what you read are two
        Live streams, and a turn with seconds of audio but few words lost part of its transcript. `held_s`: how
        long her audio waited for her text (the cost of dropping turns with no text)."""
        audio_s, words = round(self._sara_audio_s, 2), self._sara_words
        self._sara_audio_s, self._sara_words = 0.0, 0
        if not audio_s and not words:
            return
        held = {"held_s": self._held_s} if self._held_s is not None else {}
        self.tools._emit("sara_turn", {"audio_s": audio_s, "words": words, "interrupted": interrupted} | held)
        self._sara_turns += 1
        if self._sara_turns == 1 and interrupted:
            self.tools.greeting_cut = True
        # shortcut: speech runs at ~2-3 words/s; under 0.5 words/s over 2 s is flagged. Tune it on real calls.
        if not interrupted and audio_s >= 2.0 and words < audio_s * 0.5:
            flag = {"kind": "speech_without_text", "hard": False, "audio_s": audio_s, "words": words}
            self.tools._emit("transcript_flag", flag | ({"dropped": True} if dropped else {}))

    async def _ticks(self, queue: LiveRequestQueue) -> None:
        while True:
            await asyncio.sleep(self.tick_s)
            if self._ending:
                if time.monotonic() - self._ending_at > self.grace_s:
                    return
                continue
            match self.timer.check():
                case "warn":
                    cue(queue, TIME_WARNING_CUE)
                    self.tools._emit("limit", {"kind": "call_time_warning"})
                case "end":
                    # shortcut: code cannot tell whether the issue was solved, so every call that reaches the
                    # limit gets a call_time_limit ticket (one per call); revisit if staff find them noisy.
                    await self.tools.transfer_to_human("call_time_limit")
                    self.tools.state.outcome = "time_limit"
                    self._end("time_limit")
                    return

    async def _relay_events(self) -> None:
        """The code layer's events (tool calls, brain steps, flags, tickets) to the browser's brain panel."""
        observer = self.tools.observer
        if observer is None:
            return await asyncio.Event().wait()
        async with observer.bus.subscribe(self.call_id) as events:
            while True:
                e = await events.get()
                if progress := self._lookup_progress(e.kind, e.data):
                    await self.send(progress)
                if e.kind not in TRACE_ONLY:
                    await self.send({"type": "call_event", "kind": e.kind, "data": e.data})

    @staticmethod
    def _lookup_progress(kind: str, data: dict) -> dict | None:
        """Publish the screened topic and actual stages without internal names."""
        if not (request_id := data.get("request_id")):
            return None
        event = {"type": "work_progress", "request_id": request_id}
        if kind == "lookup_started":
            if data.get("topic"):
                event["topic"] = data["topic"]
            return event | {"phase": "start", "stage": "checking", "language": data["language"]}
        if kind == "lookup_finished":
            return event | {"phase": "end"}
        if kind == "lookup_attempt" and data.get("attempt", 1) > 1:
            return event | {"phase": "update", "stage": "delayed"}
        if kind == "brain_step" and (stage := PROGRESS_STAGES.get(data.get("step"))):
            return event | {"phase": "update", "stage": stage}
        return None
