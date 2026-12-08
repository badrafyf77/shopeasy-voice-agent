"""The audio of a real call (plan 12.5, EVALS-DESIGN §14 Q1 = yes): one stereo WAV per call, the caller on the
left and Sara on the right, so a reviewer hears the call and an ASR mistake (`Hear`) can be told from a missing
transcript (`Speak`). Saved in data/ (gitignored), deleted with the call log after the retention days.

Both tracks are placed on one timeline by arrival time. Sara's audio comes faster than real time and the
browser queues it, so each chunk starts when the previous one ends; an interruption cuts her track where
the browser stopped playing.
"""

from __future__ import annotations

import base64
import time
import wave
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
