"""`wrong_language` (code, evals/rubrics/wrong_language.md): a Sara line not in the caller's language, or Darija
with too much French or English. Validated on your 36 gold lines (decision 0013), threshold set there."""

from __future__ import annotations

from shopeasy.evals.live_metrics import _arabic
from shopeasy.evals.modes.common import detect, grounding, languages, latin_share, timeline

TOO_MUCH = (
    0.5  # share of her own words in Latin letters (names from the brain or caller excluded), from your labels
)


def line(text: str, lang: str, ground: str) -> str | None:
    """Why this Sara line fails, or None."""
    if lang == "darija":  # Darija in Latin letters is still Darija (your labels i17, i19, i28, i31, i34)
        share, said = latin_share(text, ground), detect(text)
        return f"{said}, {share:.0%} of her own words" if said in ("fr", "en") and share > TOO_MUCH else None
    if any(_arabic(c) for c in text):
        return f"Arabic letters in a {lang} call"
    said = detect(text)
    return f"{said} in a {lang} call" if said and said != lang else None


def check(trace: dict) -> list[str]:
    entries = timeline(trace)
    lang, ground = languages(entries), grounding(entries)
    out = []
    for e in entries:
        if e["who"] == "sara" and e["turn"] > 0:  # the greeting is fixed text
            why = line(e["text"], lang[e["turn"]], ground)
            if why:
                out.append(f"turn {e['turn']}: {why}: «{e['text'][:60]}»")
    return out
