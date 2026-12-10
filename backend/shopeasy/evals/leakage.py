"""Leakage check (plan 16.5, EVALS-DESIGN §7, ch9): no golden input inside a prompt that answers or judges it.

A golden case's caller lines must not appear in Sara's instruction and tool descriptions, the brain's
instructions and demos, or a judge's rubric rules and few-shot examples. Free, no model calls: runs in GitHub
CI on every commit.

    uv run python -m shopeasy.evals.leakage        # exit 1 and the leaks when a golden line is found
"""

from __future__ import annotations

import re
import sys

import yaml

from shopeasy.config.settings import REPO_ROOT

MIN_CHARS = 20  # shorter lines ("yes, it's me") are everyday words, not a leak


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.lower())).strip()


def golden_lines() -> dict[str, list[str]]:
    """Each golden case's caller lines, from its scenario."""
    cases = yaml.safe_load((REPO_ROOT / "evals" / "golden" / "cases.yaml").read_text())["cases"]
    data = {}
    out: dict[str, list[str]] = {}
    for c in cases:
        if c["dataset"] not in data:
            raw = yaml.safe_load((REPO_ROOT / "evals" / "datasets" / f"{c['dataset']}.yaml").read_text())
            data[c["dataset"]] = {s["id"]: s for s in raw}
        turns = data[c["dataset"]][c["scenario"]]["turns"]
        lines = [t.get("customer") or t.get("customer_words") or "" for t in turns]
        out[c["id"]] = [x for x in (norm(line) for line in lines) if len(x) >= MIN_CHARS]
    return out


def prompts() -> dict[str, str]:
    """Every prompt text that answers a call or judges one."""
    from shopeasy.evals import measure
    from shopeasy.evals.modes import judge as J

    out = {
        "Sara (instruction and tools)": (REPO_ROOT / "backend/shopeasy/live/agent.py").read_text(),
        "brain (instructions)": (REPO_ROOT / "backend/shopeasy/brain/signatures.py").read_text(),
    }
    program = REPO_ROOT / "programs" / "shop_brain.json"  # an optimized brain's demos, when one exists
    if program.exists():
        out["brain (demos)"] = program.read_text()
    for name in measure.JUDGED:
        train = measure.split_items(name).get("train", [])
        out[f"judge {name}"] = J.rules(name) + "\n" + J.shots(train, measure.mode(name).K)
    return out


def leaks() -> list[str]:
    texts = {k: norm(v) for k, v in prompts().items()}
    return [
        f"{case}: «{line[:80]}» is in {where}"
        for case, lines in golden_lines().items()
        for line in lines
        for where, text in texts.items()
        if line in text
    ]


def main() -> None:
    found = leaks()
    print("\n".join(found) or f"no leak: {sum(map(len, golden_lines().values()))} golden lines checked")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
