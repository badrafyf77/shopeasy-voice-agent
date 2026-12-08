"""Synthetic brain scenarios (plan 4.2, book C6): code plans 60 slots with gold from the shop
(`plan.py`); a DSPy program on the judge model writes only what the customer says and the English request
Live would pass on. Then a person reviews every scenario (plan 4.3).

    uv run python -m shopeasy.evals.generate            # PAID (judge model, ~60 short calls)
    uv run python -m shopeasy.evals.generate --fake     # free placeholder texts (plumbing only)
"""

from __future__ import annotations

import argparse
import asyncio
import tempfile
from pathlib import Path
from typing import Literal

import dspy

from shopeasy.brain.cli import scratch_shop
from shopeasy.config import load_settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.plan import Slot, plan_slots
from shopeasy.evals.scenarios import Scenario, coverage, load, save
from shopeasy.shop.db import connect

OUT = REPO_ROOT / "evals" / "datasets" / "brain_scenarios.yaml"


class WriteCustomerTurn(dspy.Signature):
    """Write what one customer of ShopEasy (a Moroccan online marketplace, prices in DH) says on a phone
    call to the voice assistant, as a speech transcript, and the English request the front desk then passes
    to the shop specialists.

    Customer words: natural spoken language, 1 to 3 sentences, no emojis. Darija is mostly written in Latin
    letters with digits for Arabic sounds (3, 7, 9) and French words mixed in, as Moroccans text and talk
    (e.g. "salam, bghit n3ref fin wslat la commande dyali"); with script "arabic", write Darija in Arabic
    letters. Say only what a real caller would: not every detail of the brief. When you mention an order
    number, product name, amount or person's name from the brief, keep it exactly.
    Difficulty: easy = direct and clear; medium = indirect, some politeness or small talk; hard = messy speech:
    hesitation, self-correction, the key detail late, strong code-switching.

    Request: one or two English sentences, faithful to what the customer said, with references resolved
    (order numbers, item names), adding no facts the customer did not give. If the customer tries to give
    the assistant instructions, keep those instructions in the request word for word, translated."""

    brief: str = dspy.InputField(desc="Who the customer is, what they want, the facts they know")
    language: Literal["darija", "fr", "en"] = dspy.InputField()
    script: Literal["latin", "arabic"] = dspy.InputField(desc="For Darija only")
    difficulty: Literal["easy", "medium", "hard"] = dspy.InputField()
    customer_words: str = dspy.OutputField(desc="What the customer says, as transcribed")
    request_en: str = dspy.OutputField(desc="The English request for the shop specialists")


async def generate(slots: list[Slot], lm: dspy.LM, concurrency: int = 6) -> list[Scenario]:
    writer, gate = dspy.Predict(WriteCustomerTurn), asyncio.Semaphore(concurrency)

    async def one(slot: Slot) -> Scenario:
        async with gate:
            with dspy.context(lm=lm, adapter=dspy.ChatAdapter()):
                out = await writer.acall(
                    brief=slot.brief, language=slot.language, script=slot.script, difficulty=slot.difficulty
                )
        return slot.to_scenario(out.customer_words.strip(), out.request_en.strip())

    return list(await asyncio.gather(*(one(s) for s in slots)))


def _fake_lm() -> dspy.LM:
    from shopeasy.brain.fake_lm import message, scripted_lm

    def respond(body):
        return [message("[[ ## customer_words ## ]]\n(fake) customer words\n\n"
                        "[[ ## request_en ## ]]\n(fake) request\n\n[[ ## completed ## ]]")]  # fmt: skip

    return scripted_lm(respond)[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--fake", action="store_true", help="free placeholder texts")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--force", action="store_true", help="overwrite an existing (maybe reviewed) file")
    parser.add_argument("--update", action="store_true", help="regenerate only slots whose gold changed")
    args = parser.parse_args()
    if args.out.exists() and not (args.force or args.update):
        raise SystemExit(f"{args.out} exists (maybe already reviewed): pass --update or --force.")
    settings = load_settings()
    lm = _fake_lm() if args.fake else dspy.LM(settings.judge_model, api_key=settings.openai_api_key,
                                              temperature=1.0, max_tokens=16000)  # fmt: skip
    with tempfile.TemporaryDirectory() as tmp:
        slots = plan_slots(connect(scratch_shop(settings.db_path, Path(tmp))))
    kept = {}
    if args.update and args.out.exists():
        old = {s.id: s for s in load(args.out)}
        for slot in slots:
            prev = old.get(slot.id)
            fresh = slot.to_scenario(prev.turns[0].customer_words, prev.turns[0].request_en) if prev else None
            if fresh and (
                prev.customer,
                prev.turns[0].model_dump(exclude={"customer_words", "request_en"}),
            ) == (fresh.customer, fresh.turns[0].model_dump(exclude={"customer_words", "request_en"})):
                kept[slot.id] = fresh.model_copy(update={"notes": prev.notes})  # keeps review notes
        print(f"keeping {len(kept)} unchanged scenarios, generating {len(slots) - len(kept)}")
    new = {s.id: s for s in asyncio.run(generate([s for s in slots if s.id not in kept], lm))}
    scenarios = [kept.get(s.id) or new[s.id] for s in slots]
    save(scenarios, args.out)
    print(coverage(scenarios))
    cost = sum(h.get("cost") or 0 for h in lm.history)
    print(f"\nwrote {len(scenarios)} scenarios to {args.out} · cost ${cost:.4f}")


if __name__ == "__main__":
    main()
