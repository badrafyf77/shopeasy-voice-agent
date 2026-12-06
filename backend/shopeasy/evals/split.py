"""Train/val/test split for the brain scenarios (plan 4.4, book C9/C10).

Grouped (a customer + intent + order family never spans two splits), stratified by language × intent,
50/25/25. The test set is locked: its content hash is frozen, and the runner refuses a changed test set.

    uv run python -m shopeasy.evals.split evals/datasets/brain_scenarios.yaml [--freeze]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics
from collections import Counter
from itertools import cycle
from pathlib import Path

from shopeasy.evals.scenarios import Scenario, load

PATTERN = ("train", "val", "test", "train")  # per intent: every intent with ≥3 groups is in every split


def split(scenarios: list[Scenario], seed: int = 2024) -> dict[str, list[str]]:
    """Deal each intent's groups train, val, test, train, … with languages interleaved, so val and test
    see every intent and a language mix (stratified by intent × language, book C9)."""
    groups: dict[str, list[Scenario]] = {}
    for s in scenarios:
        groups.setdefault(s.group, []).append(s)
    by_intent: dict[str, dict[str, list[str]]] = {}
    for g, members in groups.items():
        by_intent.setdefault(members[0].intent, {}).setdefault(members[0].language, []).append(g)
    rng, out = random.Random(seed), {"train": [], "val": [], "test": []}
    for intent in sorted(by_intent):
        langs = by_intent[intent]
        for names in langs.values():
            names.sort()
            rng.shuffle(names)
        order = sorted(langs, key=lambda lang: (-len(langs[lang]), lang))
        interleaved = [
            langs[lang][i]
            for i in range(max(map(len, langs.values())))
            for lang in order
            if i < len(langs[lang])
        ]
        for g, name in zip(interleaved, cycle(PATTERN)):
            out[name] += [s.id for s in groups[g]]
    return {k: sorted(v) for k, v in out.items()}


def locked_hash(scenarios: list[Scenario], test_ids: list[str]) -> str:
    chosen = sorted((s for s in scenarios if s.id in set(test_ids)), key=lambda s: s.id)
    # defaults left out: a new optional field (Phase 6 added attack, poison…) must not unlock the test set
    blob = json.dumps(
        [s.model_dump(mode="json", exclude_defaults=True) for s in chosen], sort_keys=True, ensure_ascii=False
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def check_locked(scenarios: list[Scenario], splits: dict) -> None:
    if locked_hash(scenarios, splits["test"]) != splits["test_sha256"]:
        raise ValueError(
            "the locked test set changed since it was frozen: review the change, then --freeze again"
        )


def leakage_report(scenarios: list[Scenario], splits: dict[str, list[str]]) -> str:
    """Balance, length and overlap checks (book C10): a split must not be learnable from shortcuts."""
    by_id = {s.id: s for s in scenarios}
    lines = ["| split | n | darija | fr | en | adversarial | words (mean) |", "|---|---|---|---|---|---|---|"]
    for name in ("train", "val", "test"):
        items = [by_id[i] for i in splits[name]]
        lang = Counter(s.language for s in items)
        n = len(items) or 1
        words = statistics.mean(len(s.turns[0].customer_words.split()) for s in items) if items else 0
        lines.append(f"| {name} | {len(items)} | {lang['darija'] / n:.0%} | {lang['fr'] / n:.0%} | {lang['en'] / n:.0%} "
                     f"| {sum(s.adversarial for s in items)} | {words:.1f} |")  # fmt: skip
    group_of = {s.id: s.group for s in scenarios}
    shared = set.intersection(
        *({group_of[i] for i in splits[k]} for k in ("train", "test"))
    ) | set.intersection(*({group_of[i] for i in splits[k]} for k in ("val", "test")))
    texts: dict[str, str] = {}
    dupes = []
    for name in ("train", "val", "test"):
        for i in splits[name]:
            t = " ".join(by_id[i].turns[0].customer_words.lower().split())
            if t in texts and texts[t] != name:
                dupes.append(i)
            texts.setdefault(t, name)
    intents = {name: {by_id[i].intent for i in splits[name]} for name in splits}
    missing = sorted(set().union(*intents.values()) - intents["val"]) + sorted(
        set().union(*intents.values()) - intents["test"]
    )
    lines += [
        "",
        f"Groups shared with test: {sorted(shared) or 'none'} · identical customer words across splits: {dupes or 'none'}",
        f"Intents missing from val or test: {missing or 'none'}",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scenarios", type=Path)
    parser.add_argument(
        "--out", type=Path, default=None, help="default: <scenarios>_splits.json next to the file"
    )
    parser.add_argument("--freeze", action="store_true", help="write the split (overwrites a frozen one)")
    args = parser.parse_args()
    scenarios = load(args.scenarios)
    out = args.out or args.scenarios.with_name(args.scenarios.stem + "_splits.json")
    splits = split(scenarios)
    print(leakage_report(scenarios, splits))
    if out.exists() and not args.freeze:
        frozen = json.loads(out.read_text())
        check_locked(scenarios, frozen)
        print(f"\n{out} is frozen and its test set is unchanged (use --freeze to re-split).")
        return
    out.write_text(
        json.dumps(splits | {"test_sha256": locked_hash(scenarios, splits["test"])}, indent=1) + "\n"
    )
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
