"""Sara's recorded greeting and archived waiting audio fixtures. Only the greeting is served."""

from __future__ import annotations

import base64
from functools import cache
from pathlib import Path

PATH = Path(__file__).parent / "waiting"
GREETING_TEXT = "سَلَام عليكم، معاكم سارة من ShopEasy، هاد المكالمة مسجلة ومكتوبة."
MIME = "audio/pcm;rate=24000"  # what Live speaks, so the page plays it like Sara's own audio
LINES = {
    ("darija", 1): "غير لحظة، نشوف ليك.",
    ("darija", 2): "بقا معايا غير شوية، باقي كنشوف.",
    ("darija", 3): "غير شوية ديال الصبر معايا، باقي كنقلب ليك.",
    ("darija", 4): "سمح ليا إلا طولت عليك، باقي كنتسنى الجواب.",
    ("darija", 5): "سمح ليا على هاد التأخير، باقي ما وصلني والو.",
    ("fr", 1): "Un instant, je regarde.",
    ("fr", 2): "Je cherche encore, merci de patienter.",
    ("en", 1): "One moment, I'm checking.",
    ("en", 2): "Still checking, thanks for waiting.",
    ("msa", 1): "لحظة من فضلك، أتحقق من ذلك.",
    ("msa", 2): "ما زلت أتحقق، شكراً لصبرك.",
}


@cache
def greeting_audio() -> str | None:
    """The approved Darija opening in Sara's 24 kHz PCM format."""
    file = PATH / "darija-greeting.pcm"
    return base64.b64encode(file.read_bytes()).decode("ascii") if file.exists() else None
