"""Sara's recorded greeting, played at the start of every call."""

from __future__ import annotations

import base64
from functools import cache
from pathlib import Path

PATH = Path(__file__).with_name("greeting.pcm")
GREETING_TEXT = "سَلَام عليكم، معاكم سارة من ShopEasy، هاد المكالمة مسجلة ومكتوبة."
MIME = "audio/pcm;rate=24000"  # what Live speaks, so the page plays it like Sara's own audio


@cache
def greeting_audio() -> str | None:
    """The approved Darija opening in Sara's 24 kHz PCM format."""
    return base64.b64encode(PATH.read_bytes()).decode("ascii") if PATH.exists() else None
