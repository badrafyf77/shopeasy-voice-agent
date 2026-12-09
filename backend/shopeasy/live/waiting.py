"""Sara's waiting lines (change D, 2026-12-09): recorded once in her Live voice (scripts/record_waiting_lines.py)
and played by code when she asks the brain, and again if the brain is still working. On real calls Sara's own
fillers said things that sounded like answers ("I have no information on that") and repeated themselves."""

from __future__ import annotations

import base64
from functools import cache
from pathlib import Path

PATH = Path(__file__).parent / "waiting"
MIME = "audio/pcm;rate=24000"  # what Live speaks, so the page plays it like Sara's own audio
LINES = {
    ("darija", 1): "لحظة، غادي نشوف ليك هادشي.",
    ("darija", 2): "مازال كنشوف، بقا معايا شوية.",
    ("fr", 1): "Un instant, je regarde.",
    ("fr", 2): "Je cherche encore, merci de patienter.",
    ("en", 1): "One moment, I'm checking.",
    ("en", 2): "Still checking, thanks for waiting.",
    ("msa", 1): "لحظة من فضلك، أتحقق من ذلك.",
    ("msa", 2): "ما زلت أتحقق، شكراً لصبرك.",
}


@cache
def waiting_line(language: str | None, stage: int) -> str | None:
    """Base64 PCM of the line for this language (Darija when unknown); None if it was never recorded."""
    lang = language if (language, stage) in LINES else "darija"
    file = PATH / f"{lang}-{stage}.pcm"
    return base64.b64encode(file.read_bytes()).decode("ascii") if file.exists() else None
