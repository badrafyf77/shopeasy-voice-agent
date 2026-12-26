"""The audio of a real call: one stereo WAV per call, the caller on the
left and Sara on the right, so a reviewer hears the call and an ASR mistake (`Hear`) can be told from a missing
transcript (`Speak`). Saved in data/ (gitignored), deleted with the call log after the retention days.

Both tracks are placed on one timeline by arrival time. Sara's audio comes faster than real time and the
browser queues it, so each chunk starts when the previous one ends; an interruption cuts her track where
the browser stopped playing.
"""

from __future__ import annotations

import base64
import re
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

RATE = 16000  # the browser's microphone; Sara's 24 kHz is resampled to it
JUMP_S = 0.3  # a gap in the caller's stream longer than this (muted mic, network) is kept as silence


def to_16k(pcm: bytes, rate: int) -> bytes:
    """16-bit mono PCM at `rate` → 16 kHz.
    shortcut: linear interpolation without a low-pass filter (slight aliasing above 8 kHz, harmless for speech
    recognition); use a proper resampler if clips ever sound wrong."""
    if rate == RATE:
        return pcm
    x = np.frombuffer(pcm, "<i2").astype(np.float32)
    n = round(len(x) * RATE / rate)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).round().astype("<i2").tobytes()


def rate_of(mime_type: str | None, default: int = 24000) -> int:
    for part in (mime_type or "").split(";"):
        if part.strip().startswith("rate="):
            return int(part.strip()[5:])
    return default


def pcm_seconds(data: str | bytes, mime_type: str | None) -> float:
    """Length of a base64 (or raw) 16-bit mono PCM chunk."""
    n = len(base64.b64decode(data)) if isinstance(data, str) else len(data)
    return n / 2 / rate_of(mime_type)


_ENDED = re.compile(r"[.!?؟…][\s\"'»”)\u200b-\u200f]*$")
# Audio past the last transcribed word: at most 3.7 s in 783 complete lines, at least 4.7 s in the 5 lines whose
# transcript lost its end.
GAP_TAIL_S = 4.0


def cut_line(text: str, tail_s: float) -> str | None:
    """For a line that stops mid-sentence: "gap" when Sara's audio goes on after the last transcribed word (only the
    transcript is short), else "cut". None for a finished sentence.
    shortcut: a sentence without its final period also counts as cut (2 in 793 lines)."""
    if not text.strip() or _ENDED.search(text):
        return None
    return "gap" if tail_s > GAP_TAIL_S else "cut"


class CallRecorder:
    def __init__(self, path: Path, clock=time.monotonic):
        self.path, self._clock = Path(path), clock
        self._t0 = clock()
        self._caller, self._sara = bytearray(), bytearray()
        self._sara_end = 0  # byte offset where Sara's queued audio ends

    def _now(self) -> int:  # byte offset of "now" on the timeline
        return int((self._clock() - self._t0) * RATE) * 2

    def caller(self, pcm: bytes) -> None:
        """A chunk of the caller's microphone (16 kHz) as it arrives."""
        now = self._now()
        if now - len(self._caller) > JUMP_S * RATE * 2:
            self._caller.extend(bytes(now - len(self._caller)))
        self._caller.extend(pcm[: len(pcm) // 2 * 2])

    def sara(self, data: str | bytes, mime_type: str | None) -> None:
        pcm = to_16k(base64.b64decode(data) if isinstance(data, str) else data, rate_of(mime_type))
        start = max(self._now(), self._sara_end)
        if len(self._sara) < start:
            self._sara.extend(bytes(start - len(self._sara)))
        self._sara[start : start + len(pcm)] = pcm
        self._sara_end = start + len(pcm)

    def interrupted(self) -> None:
        """The caller barged in: the browser drops Sara's queued audio now."""
        now = self._now()
        if self._sara_end > now:
            del self._sara[now:]
            self._sara_end = now

    def save(self) -> dict | None:
        """Writes the WAV (atomically); None when nothing was heard or said."""
        n = max(len(self._caller), len(self._sara)) // 2
        if n == 0:
            return None
        stereo = np.zeros((n, 2), "<i2")
        for ch, track in enumerate((self._caller, self._sara)):
            samples = np.frombuffer(bytes(track), "<i2")
            stereo[: len(samples), ch] = samples
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(stereo.tobytes())
        tmp.replace(self.path)
        return {"file": self.path.name, "seconds": round(n / RATE, 1), "channels": ["caller", "sara"]}


STEP_S = 0.1  # one loudness value per 100 ms
VOICE = (
    300  # shortcut: a fixed RMS level for "someone speaks"; make it relative if a quiet microphone is missed
)
PAUSE_S = 2.0  # a longer silence means the caller's earlier sound was not part of this line


def loudness(path: Path) -> dict | None:
    """How loud each side is over a saved call, for the review page's two tracks. None without a readable WAV."""
    try:
        with wave.open(str(path)) as w:
            window = int(w.getframerate() * STEP_S)
            audio = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2)
    except (OSError, EOFError, wave.Error):
        return None
    windows = audio[: len(audio) // window * window].reshape(-1, window, 2).astype(np.float32)
    rms = np.sqrt((windows**2).mean(axis=1)).round().astype(int)
    return {"step": STEP_S, "caller": rms[:, 0].tolist(), "sara": rms[:, 1].tolist()}


def line_starts(trace: dict, sound: dict | None) -> list[float]:
    """Seconds into the recording where each transcript line begins. Sara's text arrives with her voice. The
    caller's text arrives after they spoke, so their line starts where that last stretch of sound began."""
    t0 = datetime.fromisoformat(trace["started_at"]) if trace["started_at"] else None

    def at(stamp: str) -> float:
        return max(0.0, (datetime.fromisoformat(stamp) - t0).total_seconds())

    spoken: dict[str, list[tuple[float, float]]] = {"in": [], "out": []}
    first: dict[str, float] = {}
    for chunk in trace["raw"]:
        first.setdefault(chunk["dir"], at(chunk["at"]))
        if not chunk["partial"]:
            spoken[chunk["dir"]].append((first.pop(chunk["dir"]), at(chunk["at"])))

    starts, heard = [], 0.0
    for line in trace["turns"]:
        caller, end = line["role"] == "customer", at(line["at"])
        start = next((a for a, b in spoken["in" if caller else "out"] if abs(b - end) <= 1), end)
        if caller:
            shown = start
            if sound:
                loud = [
                    i * STEP_S
                    for i, v in enumerate(sound["caller"])
                    if v > VOICE and heard <= i * STEP_S <= shown
                ]
                for a, b in zip([None, *loud], loud, strict=False):
                    if a is None or b - a > PAUSE_S:
                        start = b
            heard = shown
        starts.append(round(start, 1))
    return starts


def reply_waits(turns: list[dict], sound: dict | None) -> list[float | None]:
    """For each caller line, the silence between their last sound and Sara's voice, both heard in the recording:
    the transcript's times cannot tell, the caller's text often comes late. None when it was not heard (a typed
    line, no recording), when Sara said nothing before the next line, or when she spoke before they stopped."""
    waits: list[float | None] = [None] * len(turns)
    if not sound:
        return waits
    caller, sara = ([v > VOICE for v in sound[side]] for side in ("caller", "sara"))
    starts = [round(t["start"] / STEP_S) for t in turns]
    for i, line in enumerate(turns):
        if line["role"] != "customer":
            continue
        end = next((s for t, s in zip(turns[i + 1 :], starts[i + 1 :], strict=True) if t["role"] == "customer"), len(sara))  # fmt: skip
        n = starts[i]
        while n < end and any(sara[n : n + 5]):  # they spoke over her: her old sentence is not the answer
            n += 1
        reply = next((k for k in range(n, end) if sara[k]), None)
        if reply is None:
            continue
        loud = [k for k in range(starts[i], reply) if caller[k]]
        if loud and reply - loud[-1] > 1:
            waits[i] = round((reply - loud[-1] - 1) * STEP_S, 1)
    return waits


_first_waits: dict[Path, float | None] = {}  # a saved recording never changes: each one is read once


def first_wait(trace: dict, path: Path) -> float | None:
    """How long the caller waited for Sara's first answer in a finished call. None when it was not heard."""
    if path not in _first_waits:
        sound = loudness(path)
        if sound is None:
            return None  # maybe not saved yet: look again next time
        turns = [t | {"start": s} for t, s in zip(trace["turns"], line_starts(trace, sound), strict=True)]
        _first_waits[path] = next((w for w in reply_waits(turns, sound) if w is not None), None)
    return _first_waits[path]
