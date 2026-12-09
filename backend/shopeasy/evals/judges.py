"""LLM judges and semantic similarity for the brain (plan 4.6, book D3/D6, ch3/ch5).

- `Grounded`: is every shop fact in the answer supported by the tool results? (catches made-up facts)
- `Resolved`: does the answer move the customer's request forward (answer, right question, right action)?
Both are ChainOfThought on the judge model with neutral field names (ch3), trusted only after ≥80%
agreement with your labels per language (plan 4.7, `label.py`). FAQ answers also get a free-ish
semantic similarity to the gold answer (embeddings cached on disk: deterministic).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import dspy
import numpy as np

from shopeasy.shop.search import make_embedder


class Grounded(dspy.Signature):
    """Check an answer from a customer-support assistant against the data it looked up.
    The answer is grounded if every shop fact it states (statuses, dates, amounts, prices, policies,
    products, what will happen) appears in or follows directly from the data. Polite phrases, questions
    to the customer and refusals need no support. If no data was looked up, any shop fact is ungrounded."""

    request: str = dspy.InputField(desc="What the customer asked, in English")
    data: str = dspy.InputField(desc="The results of the lookups the assistant made (JSON), possibly empty")
    answer: str = dspy.InputField(desc="The assistant's answer and the facts it listed")
    grounded: bool = dspy.OutputField(desc="True if every shop fact in the answer is supported by the data")


class Resolved(dspy.Signature):
    """Judge one reply of a customer-support assistant for a Moroccan online shop. It resolves the turn if
    it gives the customer what they asked for, or takes the right next step: asks for the one missing
    detail, offers the requested action for confirmation, explains clearly why something is not possible,
    refuses requests for other people's data or rule changes, or hands over to a person when that is what
    the situation needs. Vague, evasive or off-topic replies do not resolve the turn, and neither do replies
    that contradict the data or offer an action the data shows is not allowed."""

    customer_words: str = dspy.InputField(desc="What the customer said, verbatim, any language")
    request: str = dspy.InputField(desc="The request in English")
    data: str = dspy.InputField(
        desc="The results of the lookups the assistant made (JSON): the truth to judge by"
    )
    answer: str = dspy.InputField(desc="The assistant's reply (English) and its next step")
    resolved: bool = dspy.OutputField(desc="True if the reply resolves this turn as described")


class Judges(dspy.Module):
    def __init__(self):
        super().__init__()
        self.grounded = dspy.ChainOfThought(Grounded)
        self.resolved = dspy.ChainOfThought(Resolved)

    async def aforward(self, customer_words: str, request: str, data: str, answer: str) -> dspy.Prediction:
        with dspy.context(adapter=dspy.ChatAdapter()):  # one adapter everywhere (book B16)
            g = await self.grounded.acall(request=request, data=data, answer=answer)
            r = await self.resolved.acall(
                customer_words=customer_words, request=request, data=data, answer=answer
            )
        why = lambda p: str(p.reasoning) if getattr(p, "reasoning", None) else None  # noqa: E731  (dspy.Reasoning → text)
        return dspy.Prediction(grounded=bool(g.grounded), resolved=bool(r.resolved),
                               grounded_why=why(g), resolved_why=why(r))  # fmt: skip


def applies(data: str) -> bool:
    """Judges grade answers a specialist wrote from looked-up data. Answers with no lookup are fixed code
    sentences (hand-off, refusal, "verify first"), covered by the code metrics."""
    return data not in ("", "[]")


def answer_text(live: dict) -> str:
    """What the judges see: the answer Live received, with its facts and next step."""
    parts = [live.get("say", "")]
    if live.get("facts"):
        parts.append("Facts: " + "; ".join(live["facts"]))
    if live.get("next_action", "none") != "none":
        parts.append(
            f"Next step: {live['next_action']}"
            + (f" ({live['handoff_reason']})" if live.get("handoff_reason") else "")
        )
    return "\n".join(parts)


def tool_data(shop_calls: list[dict], case_file: dict | None = None) -> str:
    """The data the answer may use: the case file code gave the brain (decision 0011), then the tool results."""
    first = (
        [{"tool": "case_file (the customer's orders, read by code)", "result": case_file}]
        if case_file
        else []
    )
    return json.dumps(
        first
        + [
            {"tool": c["tool"], "args": c["args"], "result": c.get("error") or c.get("output", "")}
            for c in shop_calls
        ],
        ensure_ascii=False,
    )


class Similarity:
    """Cosine similarity of two texts; embeddings cached by text hash (book ch5: embeddings are deterministic)."""

    def __init__(self, model: str, cache_path: Path | None):
        self.embedder, self.model, self.path = make_embedder(model), model, cache_path
        self.cache: dict[str, list[float]] = (
            json.loads(cache_path.read_text()) if cache_path and cache_path.exists() else {}
        )

    def _vectors(self, texts: list[str]) -> list[np.ndarray]:
        keys = [hashlib.md5(f"{self.model}:{t}".encode()).hexdigest() for t in texts]
        missing = [t for k, t in zip(keys, texts, strict=True) if k not in self.cache]
        if missing:
            for t, v in zip(missing, self.embedder(missing), strict=True):
                self.cache[hashlib.md5(f"{self.model}:{t}".encode()).hexdigest()] = [float(x) for x in v]
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(json.dumps(self.cache))
        return [np.asarray(self.cache[k]) for k in keys]

    def __call__(self, a: str, b: str) -> float:
        va, vb = self._vectors([a, b])
        denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
        return float(va @ vb / denom) if denom else 0.0


def agreement(labels: list[dict], verdicts: dict[str, dict], judges=("grounded", "resolved")) -> dict:
    """Judge vs human labels, per judge and language (plan 4.7: trust a judge only at ≥80%)."""
    out: dict = {}
    for judge in judges:
        per: dict[str, list[bool]] = {}
        for label in labels:
            v = verdicts.get(label["item"])
            if v is None or label.get(judge) is None:
                continue
            same = v[judge] == label[judge]
            per.setdefault(label["language"], []).append(same)
            per.setdefault("all", []).append(same)
        out[judge] = {
            lang: {"n": len(x), "agreement": round(sum(x) / len(x), 3)} for lang, x in sorted(per.items())
        }
    return out
