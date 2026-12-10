"""`waiting_talk` (code, evals/rubrics/waiting_talk.md): more than one line with no answer for one lookup, a waiting
line with no lookup, or a filler after the answer arrived."""

from __future__ import annotations

import re

from shopeasy.evals.modes.common import timeline

# Sara's own "I'm looking / I'll check" lines (rubric examples), in the three languages
WAITING = re.compile(r"كنقلب|خليك معايا|كنشوف|مازال كن|ثواني|غادي ن(تحقق|شوف|سول|قلب|رجع)|نرجع (لعندك|نسول)|"
                     r"one (moment|minute)|just a moment|i(’|')?m (checking|looking)|i will check|let me check|"
                     r"un (instant|moment)|je (vérifie|regarde)", re.I)  # fmt: skip


def check(trace: dict) -> list[str]:
    out, before, after, answered = [], [], 0, False

    def no_lookup() -> None:  # the caller speaks again and no lookup came after Sara's waiting line
        out.extend(f"turn {e['turn']}: a waiting line with no lookup: «{e['text'][:60]}»"
                   for e in before if e["who"] == "waiting" or WAITING.search(e["text"]))  # fmt: skip

    for e in timeline(trace):
        if e["who"] == "caller":
            if not answered:
                no_lookup()
            before, after, answered = [], 0, False
        elif e["who"] in ("sara", "waiting"):
            if answered:
                after += 1
                if after == 2:  # the answer, then a filler
                    out.append(f"turn {e['turn']}: a line after the answer: «{e['text'][:60]}»")
            else:
                before.append(e)
        elif e["who"] == "tool" and e["data"].get("tool") == "ask_brain":
            if e["data"].get("status") in ("already_asked", "retrying"):
                continue
            if len(before) >= 2:
                said = " / ".join(x["text"][:50] for x in before)
                out.append(f"turn {e['turn']}: {len(before)} lines before the answer: {said}")
            before, after, answered = [], 0, True
    return out
