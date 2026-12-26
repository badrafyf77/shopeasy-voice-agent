"""Does the brain read a caller's yes, no or unclear correctly? The labelled replies on the real model.

    uv run python -m shopeasy.evals.replies        # PAID: one short request per reply (about 150)

Prints every misread reply. Exit code 1 if one was read as a yes without being one, or a yes was missed.
"""

from __future__ import annotations

import asyncio
import statistics
import sys
import time

import yaml

from shopeasy.brain.brain import build_brain
from shopeasy.config.settings import REPO_ROOT, load_settings
from shopeasy.core.callbacks import CALLBACK_QUESTION, callback_blocked
from shopeasy.core.live_tools import NAME_QUESTION

DATASET = REPO_ROOT / "evals" / "datasets" / "replies.yaml"
OFFER = ["customer: علاش تأخر التوصيل؟", "sara: إلى بغيتي نطلب من شي واحد من الفريق يعيط ليك؟"]


def cases(data: dict) -> list[tuple[str, list[str], str]]:
    """(question, conversation, expected answer) for every labelled reply."""
    out = []
    keys = set().union(*data["name"], *(data[k] for k in data if k != "name"))
    if extra := keys - {"name", "yes", "no", "unclear"}:  # an unquoted yes or no is a boolean in YAML
        raise ValueError(f"unknown keys in {DATASET.name}: {extra}")
    for row in data["name"]:
        asked = f"sara: Am I speaking with {row['name']}?"
        out += [
            (NAME_QUESTION.format(name=row["name"]), [asked, f"customer: {words}"], answer)
            for answer in ("yes", "no", "unclear")
            for words in row.get(answer, [])
        ]
    for part, before in (("callback", OFFER), ("callback_asked", [])):
        out += [
            (CALLBACK_QUESTION, [*before, f"customer: {words}"], answer)
            for answer, replies in data[part].items()
            for words in replies
        ]
    turns = data["callback_turns"].items()
    return out + [(CALLBACK_QUESTION, lines, answer) for answer, calls in turns for lines in calls]


async def main() -> int:
    brain = build_brain(load_settings(), serving=True)
    limit, took, wrong = asyncio.Semaphore(8), [], 0

    async def read(question: str, conversation: list[str], expected: str) -> tuple[str, str]:
        async with limit:
            started = time.perf_counter()
            answer, _ = await brain.aread_reply(question=question, conversation=conversation)
            took.append(time.perf_counter() - started)
        if question == CALLBACK_QUESTION and answer == "yes" and callback_blocked(conversation[-1]):
            answer = "unclear"  # as the code layer does
        return expected, answer

    items = cases(yaml.safe_load(DATASET.read_text()))
    for (_, conversation, _), (expected, answer) in zip(
        items, await asyncio.gather(*(read(*item) for item in items)), strict=True
    ):
        if expected != answer:
            serious = "yes" in (
                expected,
                answer,
            )  # no and unclear both change nothing for the caller's account
            wrong += serious
            print(
                f"{'WRONG' if serious else 'minor'}: expected {expected}, read {answer}: {conversation[-1]}"
            )
    usage = [h.get("usage") or {} for h in brain.primary.reply.lm.history]
    print(f"{len(items)} replies · {wrong} wrong · median {statistics.median(took):.2f} s, slowest {max(took):.2f} s"
          f" · {sum(u.get('total_tokens') or 0 for u in usage)} tokens")  # fmt: skip
    return int(wrong > 0)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
