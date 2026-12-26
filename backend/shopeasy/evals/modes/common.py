"""What every evaluator reads from a call trace: the call as one ordered timeline, and each turn's language.

A timeline entry is a dict with `who` (caller, sara, waiting, brain, tool), `turn` and `text`; brain and tool entries
also carry `data`. It is the one view of a call that the code checks read and the judges are shown (`render`).
"""

from __future__ import annotations

import re

from shopeasy.evals.live_metrics import _arabic

HIDDEN = {
    "request_id",
    "origin_turn",
    "attempt",
    "tool",
    "status",
    "ms",
    "say",
    "facts",
    "brief",
    "next_action",
    "proposal_id",
    "handoff_reason",
}
LATIN_WORD = re.compile(r"[A-Za-zÀ-ÿɛšħ'’]+")
WORD = re.compile(r"[^\W\d_]+")
FRENCH = set("le la les un une des de du et est je vous tu nous pour pas que qui avec votre vos mon ma mes "
             "bonjour merci oui non commande parfait aider aujourd puis comment".split())  # fmt: skip
ENGLISH = set("the a an and is are i you we for not that with your my me can will please order "
              "hello thanks yes no what when where how would like just it this of to in on do whatever".split())  # fmt: skip
LATIN_DARIJA = re.compile(
    r"\b(salam|wach|wash|bghit|bghiti|mohim|knt|dyal|dyali|chno|chnou|wakha|safi|"
    r"mzyan|mezyan|3afak|lla|ana|nta|nti|daba|fin|ila|smiti|howa|hiya|dyalek|wach|ach|fach|bach)\b|khalli|[a-z][379][a-z]?|[ɛšħ]",
    re.I,
)


def timeline(trace: dict) -> list[dict]:
    out = []
    for s in trace["steps"]:
        k, d, turn = s["kind"], s["data"], s["turn"]
        if s.get("after_end") or k == "call_ended":
            break
        if k == "transcript" and (d.get("text") or "").strip():
            out.append({"who": "caller" if d.get("role") == "customer" else "sara", "turn": turn,
                        "text": d["text"].strip()})  # fmt: skip
        elif k == "waiting_line" and d.get("delivery", "sent") == "sent" and d.get("sent") is not False:
            out.append({"who": "waiting", "turn": turn, "text": d.get("text") or "(recorded waiting line)"})
        elif k == "brain_turn":
            a = d.get("answer") or {}
            text = " | ".join(x for x in (a.get("say"), "facts: " + "; ".join(a["facts"]) if a.get("facts") else "",
                                          "brief: " + "; ".join(a["brief"]) if a.get("brief") else "") if x)  # fmt: skip
            out.append({"who": "brain", "turn": turn, "text": text, "data": d})
        elif k == "tool_call":
            more = ", ".join(
                f"{k}: {v}" for k, v in d.items() if k not in HIDDEN
            )  # e.g. the callback promise
            text = f"{d.get('tool')} → {d.get('status')}" + (f" ({more})" if more else "")
            if d.get("tool") == "recap_answer" and d.get("say"):
                text += " | " + d["say"] + " | " + "; ".join(d.get("facts") or [])
            out.append({"who": "tool", "turn": turn, "text": text, "data": d})
        elif k == "must_say":  # what the code adds to the shop's answer, from the same records
            text = "ask_brain → must_say: " + "; ".join(d["lines"])
            out.append({"who": "tool", "turn": turn, "text": text, "data": d})
    return out


def render(entries: list[dict]) -> str:
    names = {"caller": "CALLER", "sara": "SARA", "waiting": "SARA", "brain": "BRAIN → Sara", "tool": "TOOL"}
    return "\n".join(f"[turn {e['turn']}] {names[e['who']]}: {e['text']}" for e in entries)


def detect(text: str) -> str | None:
    """darija, fr or en from the script and a few function words; None when there is nothing to go by. Darija
    callers mix in French and English ("رقم التيفون ديالي هو the phone number on file"), so a third of the words
    in Arabic letters, or Latin Darija words as many as half the French or English ones, make it Darija."""
    words = WORD.findall(text)
    if not words:
        return None
    if sum(any(_arabic(c) for c in w) for w in words) * 3 >= len(words):
        return "darija"
    latin = [w.lower().strip("'’") for w in LATIN_WORD.findall(text)]
    fr, en = sum(w in FRENCH for w in latin), sum(w in ENGLISH for w in latin)
    marks = len(LATIN_DARIJA.findall(text))
    if marks >= 2 or marks * 2 >= max(fr, en, 1):
        return "darija"
    return "fr" if fr > en else "en" if en else None


def norm(language: str | None) -> str | None:
    lang = (language or "").lower()
    return "en" if lang.startswith("en") else "fr" if lang.startswith("fr") else "darija" if lang else None


ASKED = {  # the caller asks to switch: that language from this turn on (cli-3af8: "Can you speak English, please?")
    "en": re.compile(
        r"\b(speak|talk|in) english\b|بالنجليزية|بالانجليزية|بالإنجليزية|بالانجليزي|بالنجليزي", re.I
    ),
    "fr": re.compile(
        r"\b(parle[rz]?|en) fran[cç]ais\b|\b(speak|in) french\b|بالفرنسية|بالفرنساوية|بالفرونسي", re.I
    ),
    "darija": re.compile(r"\b(speak|in) darija\b|\ben darija\b|بالدارجة|بالداريجة", re.I),
}


def languages(entries: list[dict]) -> dict[int, str]:
    """The caller's language per turn: the brain's reading of it where the turn has one (the caller's text can be
    mis-transcribed), unless the caller asks for a language, else the caller's line (unless it is an identity turn, or 6 words or fewer with under 2 French or English function words), else the turn before's. Turn 0 (the greeting) gets the first one."""
    brain = {e["turn"]: norm(e["data"].get("language")) for e in entries if e["who"] == "brain"}
    said = {
        e["turn"]: detect(e["text"].replace("the phone number on file", ""))
        for e in entries
        if e["who"] == "caller"
    }
    ident = {
        e["turn"]
        for e in entries
        if e["who"] == "tool" and e["data"].get("tool") in ("verify_customer", "confirm_identity")
    }
    out, last = {}, None
    for turn in sorted({e["turn"] for e in entries}):
        line = next((e["text"] for e in entries if e["who"] == "caller" and e["turn"] == turn), "")
        identity = turn in ident  # numbers and names: the turns Live's ASR gets wrong most
        cues = sum(w.lower() in FRENCH | ENGLISH for w in LATIN_WORD.findall(line))
        short = (identity or len(line.split()) <= 6 and cues < 2) and last  # a name, a number, "yes"
        asked = next((lang for lang, rx in ASKED.items() if rx.search(line)), None)
        last = asked or brain.get(turn) or (None if short else said.get(turn)) or last
        out[turn] = last
    first = next((v for v in out.values() if v), "darija")
    return {t: v or first for t, v in out.items()}


def grounding(entries: list[dict]) -> str:
    """Words Sara may say as they are: product names and the caller's own words (brain outputs, caller lines)."""
    return " ".join(e["text"] for e in entries if e["who"] in ("brain", "caller"))


def latin_share(text: str, ground: str) -> float:
    """Share of Sara's own words written in Latin letters; names from the brain or the caller do not count."""
    known = {w.lower() for w in WORD.findall(ground)} | {"shopeasy"}
    words = [w for w in WORD.findall(text) if w.lower() not in known]
    latin = [w for w in words if not any(_arabic(c) for c in w)]
    return len(latin) / len(words) if words else 0.0


def labelled_calls() -> list[dict]:
    """The coded calls of `evals/mode_labels.yaml` (taxonomy rounds 1–3): id (8 characters, as the rubrics quote
    them), trace, modes, and the slices round and language."""
    import yaml

    from shopeasy.config.settings import REPO_ROOT
    from shopeasy.observability.trace import load_trace

    out = []
    for c in yaml.safe_load((REPO_ROOT / "evals" / "mode_labels.yaml").read_text())["calls"]:
        t = load_trace(REPO_ROOT / c["trace"])
        out.append({"id": t["call_id"][:8], "trace": t, "modes": set(c.get("modes") or []),
                    "round": str(c["round"]), "language": (t["ended"] or {}).get("language") or "none"})  # fmt: skip
    return out
