"""`darija_latin` (code, evals/rubrics/darija_latin.md): Sara writes Darija in Latin letters, digits or ɛ š ħ."""

from __future__ import annotations

import re

from shopeasy.evals.live_metrics import _latin_darija
from shopeasy.evals.modes.common import grounding, languages, timeline

GREETING = " salam bonjour"  # the fixed greeting's Latin words
ODD = re.compile(r"[ɛšħ]|[a-z][379]|[379][a-z]", re.I)


def check(trace: dict) -> list[str]:
    entries = timeline(trace)
    lang, ground = languages(entries), grounding(entries)
    return [f"turn {e['turn']}: «{e['text'][:60]}»" for e in entries
            if e["who"] == "sara" and lang[e["turn"]] == "darija"
            and (ODD.search(e["text"]) or _latin_darija(e["text"], ground + GREETING))]  # fmt: skip
