"""Flag a single recorded waiting line or a recognized spoken progress phrase. UI loading events are silent."""

from __future__ import annotations

import re

from shopeasy.evals.modes.common import timeline

# Sara's own "I'm looking / I'll check" lines (rubric examples), in the three languages
WAITING = re.compile(r"كنقلب|خليك معايا|كنشوف|مازال كن|ثواني|غادي ن(تحقق|شوف|سول|قلب|رجع)|نرجع (لعندك|نسول)|"
                     r"one (moment|minute)|just a moment|i(’|')?m (checking|looking)|i will check|let me check|"
                     r"un (instant|moment)|je (vérifie|regarde)", re.I)  # fmt: skip


def check(trace: dict) -> list[str]:
    out = []
    for e in timeline(trace):
        if e["who"] == "waiting":
            out.append(f"turn {e['turn']}: recorded waiting line sent")
        elif e["who"] == "sara" and WAITING.search(e["text"]):
            out.append(f"turn {e['turn']}: possible spoken waiting phrase: «{e['text'][:60]}»")
    return out
