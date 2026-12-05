"""Label brain outputs yourself, then check the judges against your labels (plan 4.7, book ch5 C5/D6).

    uv run python -m shopeasy.evals.label evals/reports/<run>/results.jsonl   # free: you label (~40 items)
    uv run python -m shopeasy.evals.label --agreement                          # PAID: judges vs your labels

For each answer: is every shop fact supported by the data (grounded)? does it resolve the turn (resolved)?
and one line saying why: the "why" is worth more than the yes/no (it becomes judge and GEPA feedback).
Labels are appended to evals/datasets/judge_labels.jsonl with everything the judges need, so the run
file is not needed later. A judge is trusted only at ≥80% agreement, per language.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Callable
from pathlib import Path

import dspy

from shopeasy.config import load_settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.evals.judges import Judges, agreement, answer_text, applies

LABELS = REPO_ROOT / "evals" / "datasets" / "judge_labels.jsonl"
REPORT = REPO_ROOT / "evals" / "reports" / "judge_agreement.md"
VERDICTS = REPO_ROOT / "evals" / "reports" / "judge_verdicts.json"  # lets labels change without paying again


def load_labels(path: Path = LABELS) -> list[dict]:
    return (
        [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
    )


def _yes_no(ask: Callable[[str], str], prompt: str) -> bool | None:
    while True:
        a = ask(prompt).strip().lower()
        if a in ("y", "yes"):
            return True
        if a in ("n", "no"):
            return False
        if a in ("s", "skip", "q", "quit"):
            return None


def label(
    results: Path, ask: Callable[[str], str] = input, say: Callable[[str], None] = print, path: Path = LABELS
) -> int:
    done = {lab["item"] for lab in load_labels(path)}
    rows = [json.loads(line) for line in results.read_text().splitlines()]
    todo = [r for r in rows if r["item"] not in done]
    say(f"{len(todo)} to label ({len(done)} already labeled). Answer y / n, s to skip, q to stop.")
    added = 0
    for i, r in enumerate(todo, 1):
        say(f"\n── {i}/{len(todo)} · {r['item']} · {r['language']} · {r['intent']}")
        say(f"customer: {r['customer_words']}\nrequest:  {r['request_en']}")
        say(f"data:     {r['data'][:1500]}")
        say(f"answer:   {answer_text(r['live'])}")
        grounded = _yes_no(ask, "grounded (every shop fact supported by the data)? ")
        if grounded is None:
            if ask("stop labeling? [y/N] ").strip().lower() in ("y", "yes"):
                break
            continue
        resolved = _yes_no(ask, "resolved (answers or takes the right next step)? ")
        if resolved is None:
            continue
        why = ask("why (one line): ").strip()
        entry = {k: r[k] for k in ("item", "language", "intent", "customer_words", "request_en", "data")}
        entry |= {"answer": answer_text(r["live"]), "grounded": grounded, "resolved": resolved, "reason": why,
                  "run": results.parent.name}  # fmt: skip
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        added += 1
    say(f"\n{added} labels added → {path}")
    return added


async def judge_labels(labels: list[dict], lm: dspy.LM, concurrency: int = 6) -> dict[str, dict]:
    judges, gate = Judges(), asyncio.Semaphore(concurrency)

    async def one(lab: dict) -> tuple[str, dict]:
        async with gate:
            with dspy.context(lm=lm):
                v = await judges.acall(customer_words=lab["customer_words"], request=lab["request_en"],
                                       data=lab["data"], answer=lab["answer"])  # fmt: skip
        return lab["item"], {"grounded": v.grounded, "resolved": v.resolved, "grounded_why": v.grounded_why,
                             "resolved_why": v.resolved_why}  # fmt: skip

    return dict(await asyncio.gather(*(one(lab) for lab in labels)))


def agreement_report(labels: list[dict], verdicts: dict[str, dict]) -> str:
    agree = agreement(labels, verdicts)
    lines = ["# Judge agreement with your labels", "", "Trusted at ≥ 80% per language (plan 4.7).", ""]
    for judge, per in agree.items():
        lines += [f"## {judge}", "", "| language | n | agreement |", "|---|---|---|"]
        lines += [
            f"| {lang} | {v['n']} | {v['agreement']:.0%}{' ✓' if v['agreement'] >= 0.8 else ' ✗'} |"
            for lang, v in per.items()
        ]
        lines.append("")
    lines += ["## Disagreements", ""]
    for lab in labels:
        v = verdicts.get(lab["item"], {})
        for judge in ("grounded", "resolved"):
            if v and v[judge] != lab[judge]:
                lines.append(
                    f"- **{lab['item']}** {judge}: you {lab[judge]} ({lab['reason']}) · judge {v[judge]} ({(v[judge + '_why'] or 'no reasoning returned')[:300]})"
                )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("results", type=Path, nargs="?", help="a run's results.jsonl to label")
    parser.add_argument("--agreement", action="store_true", help="PAID: run the judges on your labels")
    parser.add_argument("--recompute", action="store_true", help="free: agreement from the saved verdicts")
    args = parser.parse_args()
    if args.agreement or args.recompute:
        labels = [lab for lab in load_labels() if applies(lab["data"])]
        if not labels:
            raise SystemExit(f"no labels in {LABELS} yet")
        cost = 0.0
        if args.recompute:
            verdicts = json.loads(VERDICTS.read_text())
        else:
            settings = load_settings()
            lm = dspy.LM(
                settings.judge_model, api_key=settings.openai_api_key, temperature=1.0, max_tokens=16000
            )
            verdicts = asyncio.run(judge_labels(labels, lm))
            cost = sum(h.get("cost") or 0 for h in lm.history)
            VERDICTS.parent.mkdir(parents=True, exist_ok=True)
            VERDICTS.write_text(json.dumps(verdicts, indent=1, ensure_ascii=False, default=str))
        report = agreement_report(labels, verdicts)
        REPORT.write_text(report)
        print(report + f"\ncost ${cost:.4f} → {REPORT}")
    elif args.results:
        label(args.results)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
