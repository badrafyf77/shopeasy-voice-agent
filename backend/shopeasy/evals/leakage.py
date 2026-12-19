"""Leakage check (plan 16.5, EVALS-DESIGN §7, ch9): no golden input inside a prompt that answers or judges it.

A golden case's caller lines must not appear in Sara's instruction and tool descriptions, the brain's
instructions and demos, or a judge's rubric rules and few-shot examples. Free, no model calls: runs in GitHub
CI on every commit.

    uv run python -m shopeasy.evals.leakage        # check the checkout and private few-shot examples
    uv run python -m shopeasy.evals.leakage --ci   # check prompts available in a clean checkout
"""

from __future__ import annotations

import argparse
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
    thresholds = yaml.safe_load((REPO_ROOT / "evals/golden/thresholds.yaml").read_text())
    if path := thresholds["eval_set"].get("scripts"):
        for script in yaml.safe_load((REPO_ROOT / path).read_text()):
            lines = [script["opening"], script["clarification"], *(b["say"] for b in script["branches"])]
            out[script["id"]] = [x for x in map(norm, lines) if len(x) >= MIN_CHARS]
    return out


def prompts(*, include_private_examples: bool) -> dict[str, str]:
    """Prompt sources in the checkout and, locally, the actual few-shot examples."""
    from shopeasy.evals import measure
    from shopeasy.evals.modes import judge as J

    out = {
        "Sara (instruction and tools)": (REPO_ROOT / "backend/shopeasy/live/agent.py").read_text(),
        "brain (instructions)": (REPO_ROOT / "backend/shopeasy/brain/signatures.py").read_text(),
        "brain (supervisor tools)": (REPO_ROOT / "backend/shopeasy/brain/tools.py").read_text(),
        "brain (read-only tools)": (
            REPO_ROOT / "backend/shopeasy/mcp_servers/readonly/server.py"
        ).read_text(),
        "brain (write tools)": (REPO_ROOT / "backend/shopeasy/mcp_servers/readwrite/server.py").read_text(),
    }
    program = REPO_ROOT / "programs" / "shop_brain.json"  # an optimized brain's demos, when one exists
    if program.exists():
        out["brain (demos)"] = program.read_text()
    for name in measure.JUDGED:
        out[f"judge {name} (rules)"] = J.rules(name)
        if include_private_examples:
            train = measure.split_items(name).get("train", [])
            out[f"judge {name} (examples)"] = J.shots(train, measure.mode(name).K)
    return out


def leaks(*, include_private_examples: bool = True) -> list[str]:
    texts = {k: norm(v) for k, v in prompts(include_private_examples=include_private_examples).items()}
    return [
        f"{case}: «{line[:80]}» is in {where}"
        for case, lines in golden_lines().items()
        for line in lines
        for where, text in texts.items()
        if line in text
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ci", action="store_true", help="check prompts available in a clean checkout")
    args = parser.parse_args()
    found = leaks(include_private_examples=not args.ci)
    scope = "checkout prompts" if args.ci else "checkout prompts and judge examples"
    print(
        "\n".join(found)
        or f"no leak: {sum(map(len, golden_lines().values()))} golden lines checked against {scope}"
    )
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
