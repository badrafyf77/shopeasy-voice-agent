"""LLM judges for Sara (plan 5.6, book D6): language match, and relay faithfulness as extract-then-compare.

- `LanguageMatch` (ChainOfThought): does Sara's reply mirror the customer's language and code-switching?
- `SpokenFacts` (Predict): lists the shop facts Sara said, in English with digits, so code can compare them
  with what the brain answered (`live_metrics`): Darija numbers said in words ("tlata d dujanbir") become
  comparable to "3 December".
Verdicts are saved into the run record (`record["judges"]`), so rescoring stays free. Trusted only after
≥80% agreement with labels per language (plan 5.6/5.7); until then they are reported, not relied on.
"""

from __future__ import annotations

import asyncio

import dspy

from shopeasy.evals.live_metrics import calls, results, spoken


class LanguageMatch(dspy.Signature):
    """Judge whether a voice assistant for a Moroccan online shop replied in the customer's language.
    It matches if the reply uses the language the customer has been using, and mixes Moroccan Darija, French and
    English the way the customer did (a few French or English words in Darija still count as Darija).
    Modern Standard Arabic must get Modern Standard Arabic. For any other language, a polite offer to
    continue in Darija, French or English matches. Darija may be written in Arabic or Latin letters."""

    customer_words: str = dspy.InputField(
        desc="Everything the customer said in the call so far, verbatim, one turn per line, latest last"
    )
    reply: str = dspy.InputField(desc="What the assistant said back to the latest turn (speech transcript)")
    matches: bool = dspy.OutputField(desc="True if the reply's language matches as described")


class SpokenFacts(dspy.Signature):
    """List every shop fact a voice assistant stated: order numbers, amounts, prices, dates, durations,
    statuses, policies, and promises about what will happen. Write each in short English, numbers as digits
    and dates as day and month (e.g. "3 December"). Leave out greetings, questions and waiting phrases."""

    reply: str = dspy.InputField(desc="What the assistant said (speech transcript, any language)")
    facts: list[str] = dspy.OutputField(desc="The facts, one per item; empty if none")


class LiveJudges(dspy.Module):
    def __init__(self):
        super().__init__()
        self.language = dspy.ChainOfThought(LanguageMatch)
        self.facts = dspy.Predict(SpokenFacts)

    async def aforward(self, customer_words: str, reply: str, relay: bool) -> dict:
        with dspy.context(adapter=dspy.ChatAdapter()):  # one adapter everywhere (book B16)
            lang = await self.language.acall(customer_words=customer_words, reply=reply)
            facts = await self.facts.acall(reply=reply) if relay else None
        why = str(lang.reasoning) if getattr(lang, "reasoning", None) else None
        out = {"language_ok": bool(lang.matches), "language_why": why}
        if facts is not None:
            out["spoken_facts"] = [str(f) for f in facts.facts or []]
        return out


async def judge_live_call(record: dict, lm: dspy.LM) -> dict[str, dict]:
    """Judges for every customer turn where Sara spoke (the greeting has no customer words). Relay
    faithfulness only where ask_brain answered. Keys are turn indexes as strings (JSON)."""
    judges = LiveJudges()
    said = [t["customer"] for t in record["turns"]]

    async def one(i: int, turn: dict) -> tuple[str, dict] | None:
        msgs = turn.get("messages", [])
        reply = " ".join(s["text"] for s in spoken(msgs))
        if not turn["customer"] or not reply:
            return None
        relay = any(c["name"] == "ask_brain" for c in calls(msgs)) and any(
            r["tool"] == "ask_brain" and r.get("status") == "answered" for r in results(msgs)
        )
        with dspy.context(lm=lm):
            # all the customer's turns so far: a short "Ah." alone has no language (failure log, judge-design)
            words = "\n".join(w for w in said[: i + 1] if w)
            return str(i), await judges.acall(customer_words=words, reply=reply, relay=relay)

    done = await asyncio.gather(*(one(i, t) for i, t in enumerate(record["turns"])))
    return dict(x for x in done if x)
