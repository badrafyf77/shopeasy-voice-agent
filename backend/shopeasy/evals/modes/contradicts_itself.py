"""`contradicts_itself` (judge, evals/rubrics/contradicts_itself.md): two brain answers say opposite things.

The judge sees the caller's lines and the brain's outputs only. Items: the coded calls, plus a perturbed copy of
every passing call that has a brain answer: a later brain answer that states the opposite of the first one's
main fact, after a caller line with nothing new (a Fail by construction). The opposites are written once by the
brain model and saved in `evals/judges/contradicts_itself/opposites.json`, so items stay the same.
"""

from __future__ import annotations

import json

import dspy

from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.modes.common import labelled_calls, render, timeline

# The brain is OpenAI (gpt-6-luna). A Gemini judge was the plan (other family, EVALS-DESIGN §6), but the Gemini key is
# on the free tier: 20 requests a day, used up on 2026-12-10. So: another OpenAI model, a risk of self-preference.
# shortcut: same family as the brain, switch to "brain_fallback_model" once the Gemini key is paid.
MODEL, K = "judge_model", 2
TASK = ("You read the brain's answers in one call, in order, with the caller's lines between them. Fail the "
        "call if two brain answers contradict each other as the rubric says.")  # fmt: skip
OPPOSITES = REPO_ROOT / "evals" / "judges" / "contradicts_itself" / "opposites.json"
NOTHING_NEW = {"darija": "واخا، عاود ليا عافاك.", "en": "Okay, can you say that again?",
               "fr": "D'accord, vous pouvez répéter ?"}  # fmt: skip


class Opposite(dspy.Signature):
    """Rewrite a customer-support answer so that it states the opposite of its main fact (possible ↔ not
    possible, a status, a date, an amount, what the customer must do). Keep the length and the style."""

    answer: str = dspy.InputField()
    opposite: str = dspy.OutputField()


def _view(e: list[dict]) -> list[dict]:
    return [x for x in e if x["who"] in ("caller", "brain")]


def _first(e: list[dict]) -> dict | None:
    """The first brain answer with a fact in it (not a placeholder like "(answer: did not stop …)")."""
    return next(
        (
            x
            for x in e
            if x["who"] == "brain"
            and (x["data"].get("answer") or {}).get("facts")
            and not x["data"]["answer"]["say"].startswith("(")
        ),
        None,
    )


def write_opposites(lm: dspy.LM) -> None:
    """Once (PAID, cents): the opposite of the first brain answer of every passing call."""
    done = json.loads(OPPOSITES.read_text()) if OPPOSITES.exists() else {}
    with dspy.context(lm=lm):
        for c in labelled_calls():
            first = _first(timeline(c["trace"]))
            if c["id"] in done or "contradicts_itself" in c["modes"] or first is None:
                continue
            done[c["id"]] = dspy.Predict(Opposite)(answer=first["data"]["answer"]["say"]).opposite
    OPPOSITES.parent.mkdir(parents=True, exist_ok=True)
    OPPOSITES.write_text(json.dumps(done, indent=1, ensure_ascii=False))


def items() -> list[dict]:
    opposite = json.loads(OPPOSITES.read_text()) if OPPOSITES.exists() else {}
    out = []
    for c in labelled_calls():
        e = _view(timeline(c["trace"]))
        base = {"group": c["id"], "round": c["round"], "language": c["language"]}
        out.append(base | {"id": c["id"], "label": "contradicts_itself" in c["modes"], "text": render(e),
                           "synthetic": False})  # fmt: skip
        if c["id"] in opposite:
            turn = e[-1]["turn"] + 1
            lang = c["language"] if c["language"] in NOTHING_NEW else "darija"
            extra = [{"who": "caller", "turn": turn, "text": NOTHING_NEW[lang]},
                     {"who": "brain", "turn": turn, "text": opposite[c["id"]]}]  # fmt: skip
            out.append(base | {"id": c["id"] + "+opposite", "label": True, "text": render(e + extra),
                               "synthetic": True})  # fmt: skip
    return out
