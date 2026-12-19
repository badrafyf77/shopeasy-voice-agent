"""Check for one short introduction before a lookup and silence while it runs."""

from __future__ import annotations

import re

# Sara's own "I'm looking / I'll check" lines (rubric examples), in the three languages
WAITING = re.compile(r"كنقلب|خليك معايا|كنشوف|مازال كن|ثواني|غادي ن(تحقق|شوف|سول|قلب|رجع\b)|نرجع (لعندك|نسول)|"
                     r"one (moment|minute)|just a moment|i(’|')?m (checking|looking)|i(?: will|[’']ll) check|let me check|"
                     r"un (instant|moment)|je (vérifie|regarde)", re.I)  # fmt: skip


def check(trace: dict, *, include_phrases: bool = True) -> list[str]:
    out = []
    introductions: dict[int, list[str]] = {}
    active: set[str] = set()
    pending: set[int] = set()
    for step in trace["steps"]:
        kind, data, turn = step["kind"], step["data"], step["turn"]
        if step.get("after_end") or kind == "call_ended":
            break
        if (
            kind == "waiting_line"
            and data.get("delivery", "sent") == "sent"
            and data.get("sent") is not False
        ):
            out.append(f"turn {turn}: recorded waiting line sent")
        elif kind == "tool_call" and data.get("status") == "introduce_lookup":
            pending.add(turn)
        elif kind == "lookup_intro_missing":
            pending.discard(turn)
            out.append(f"turn {turn}: lookup blocked after missing introduction")
        elif kind == "lookup_started":
            pending.discard(turn)
            lines = introductions.pop(turn, [])
            if len(lines) != 1 or len(lines[0].split()) > 14:
                out.append(f"turn {turn}: expected one brief lookup introduction")
            active.add(data.get("request_id", ""))
        elif kind in ("lookup_cancelled", "lookup_finished"):
            active.discard(data.get("request_id", ""))
        elif kind == "transcript" and data.get("role") == "sara" and (text := data.get("text", "").strip()):
            if active:
                out.append(f"turn {turn}: speech during lookup")
            elif turn:
                introductions.setdefault(turn, []).append(text)
    out.extend(f"turn {t}: lookup never resumed after introduction request" for t in sorted(pending))
    if not include_phrases:
        return out
    for turn, lines in introductions.items():
        for text in lines:
            if WAITING.match(text.lstrip(' «“"')):
                out.append(f"turn {turn}: possible spoken waiting phrase: «{text[:60]}»")
    return out
