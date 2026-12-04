"""Transcript monitor (ARCHITECTURE §4): the gate's checks on Live's own output transcript, in real time.

Live may still say something the gate never saw (it speaks from its own knowledge too), so its
transcript is checked as it streams. Each problem is reported once per turn; length rules are
checked when the turn ends. Flags go to the agent-brain panel and the security log (they cannot
un-say audio; Phase 6 decides on corrections).
"""

from __future__ import annotations

from shopeasy.core.gate import Flag, OutputGate


class TranscriptMonitor:
    def __init__(self, gate: OutputGate):
        self._gate = gate
        self._turn = ""
        self._reported: set[tuple[str, str]] = set()

    def _new(self, flags: list[Flag]) -> list[Flag]:
        fresh = [f for f in flags if (f.kind, f.detail) not in self._reported]
        self._reported.update((f.kind, f.detail) for f in fresh)
        return fresh

    def _content_flags(self) -> list[Flag]:
        pii = [
            Flag(f"pii:{r.entity_type}", self._turn[r.start : r.end]) for r in self._gate.find_pii(self._turn)
        ]
        return pii + self._gate.style_flags(self._turn)

    def feed(self, chunk: str) -> list[Flag]:
        """Add a streamed transcript chunk; returns problems seen for the first time in this turn."""
        self._turn += chunk
        return self._new(self._content_flags())

    def end_turn(self) -> list[Flag]:
        flags = self._new(self._content_flags() + self._gate.length_flags(self._turn))
        self._turn, self._reported = "", set()
        return flags
