"""Your labels on 15 items (plan 10.3, book ch4/ch5: the judge is trusted only at ≥80% agreement with the
expert). The earlier 80 labels were written by Claude, not a native Darija speaker; yours check both them and
the judges. Free: the judges' verdicts were saved when they ran.

    uv run python -m shopeasy.evals.relabel          # you label (~15 min), then the report is written
    uv run python -m shopeasy.evals.relabel --report # report again from evals/datasets/relabels.jsonl

10 Live replies (does Sara answer in the customer's language? 7 Darija) and 5 brain answers (grounded,
resolved), chosen once with a fixed seed. Each shows the item without the earlier label.
"""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Callable
from pathlib import Path

from shopeasy.config.settings import REPO_ROOT

DATASETS, REPORTS = REPO_ROOT / "evals" / "datasets", REPO_ROOT / "evals" / "reports"
OUT = DATASETS / "relabels.jsonl"
PICK = {("live", "darija"): 7, ("live", "fr"): 2, ("live", "en"): 1, ("brain", "darija"): 3, ("brain", "fr"): 1,
        ("brain", "en"): 1}  # fmt: skip


def _rows(path: Path) -> list[dict]:
    return (
        [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
    )


def pick(seed: int = 10) -> list[dict]:
    """15 earlier labels, stratified by kind and language (same items every time)."""
    pools = {
        "live": _rows(DATASETS / "live_judge_labels.jsonl"),
        "brain": _rows(DATASETS / "judge_labels.jsonl"),
    }
    rng, items = random.Random(seed), []
    for (kind, lang), n in PICK.items():
        pool = [r | {"kind": kind} for r in pools[kind] if r["language"] == lang]
        items += rng.sample(pool, min(n, len(pool)))
    return items


def _yes_no(ask: Callable[[str], str], prompt: str) -> bool | None:
    while (a := ask(prompt).strip().lower()) not in ("y", "yes", "n", "no", "q"):
        pass
    return None if a == "q" else a in ("y", "yes")


def relabel(ask: Callable[[str], str] = input, say: Callable[[str], None] = print, out: Path = OUT) -> int:
    done = {r["item"] for r in _rows(out)}
    todo = [it for it in pick() if it["item"] not in done]
    say(f"{len(todo)} to label ({len(done)} done). Answer y / n, q to stop and continue later.")
    for i, it in enumerate(todo, 1):
        say(f"\n── {i}/{len(todo)} · {it['language']}\ncustomer: {it['customer_words']}")
        if it["kind"] == "live":
            say(f"Sara:     {it['reply']}")
            answers = {
                "language_ok": _yes_no(
                    ask, "does Sara answer in the customer's language (mixing like them)? "
                )
            }
        else:
            say(f"shop data: {it['data'][:1500]}\nanswer:    {it['answer']}")
            answers = {"grounded": _yes_no(ask, "grounded (every shop fact is in the data)? ")}
            if answers["grounded"] is not None:
                answers["resolved"] = _yes_no(ask, "resolved (answers it or takes the right next step)? ")
        if None in answers.values():
            break
        entry = {"item": it["item"], "kind": it["kind"], "language": it["language"], **answers,
                 "reason": ask("why (one line, optional): ").strip(), "by": "you (native speaker)"}  # fmt: skip
        with open(out, "a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return len(_rows(out))


def _live_verdicts(items: list[str]) -> dict[str, dict]:
    verdicts = {}
    for run in {i.split("/")[0] for i in items}:
        for line in (REPORTS / run / "results.jsonl").read_text().splitlines():
            r = json.loads(line)
            for turn, v in (r.get("judges") or {}).items():
                verdicts[f"{run}/{r['scenario']}#{turn}"] = v
    return verdicts


def report(out: Path = OUT) -> str:
    rows_all = _rows(out)
    mine = [r for r in rows_all if r.get("by", "").startswith("you")]
    skipped = [r for r in rows_all if not r.get("by", "").startswith("you")]
    earlier = {r["item"]: r for r in pick()}
    live = [m["item"] for m in mine if m["kind"] == "live"]
    judged = _live_verdicts(live) | json.loads((REPORTS / "judge_verdicts.json").read_text())
    rows = []  # (question, language, you, earlier label, judge)
    for m in mine:
        for q in ("language_ok", "grounded", "resolved"):
            if q in m:
                rows.append(
                    (q, m["language"], m[q], earlier[m["item"]].get(q), judged.get(m["item"], {}).get(q))
                )

    def rate(pairs: list[tuple]) -> str:
        pairs = [(a, b) for a, b in pairs if b is not None]
        return f"{sum(a == b for a, b in pairs)}/{len(pairs)}" + (
            f" = {sum(a == b for a, b in pairs) / len(pairs):.0%}" if pairs else ""
        )

    lines = ["# Your labels vs the earlier labels and the judges (plan 10.3)", "",
             f"{len(mine)} items labeled by you. Trust a judge at ≥ 80% agreement (book ch5).", "",
             "| question | language | n | you vs earlier labels (Claude) | you vs judge |", "|---|---|---|---|---|"]  # fmt: skip
    for q, lang in sorted({(r[0], r[1]) for r in rows}):
        sel = [r for r in rows if r[0] == q and r[1] == lang]
        lines.append(f"| {q} | {lang} | {len(sel)} | {rate([(r[2], r[3]) for r in sel])} | "
                     f"{rate([(r[2], r[4]) for r in sel])} |")  # fmt: skip
    if skipped:
        lines += [
            "",
            f"{len(skipped)} items were labeled by someone else ({skipped[0]['by']}): not counted above.",
        ]
    lines += ["", "## Where you disagree", ""]
    lines += [f"- {m['item']} ({q}): you {m[q]}, earlier {earlier[m['item']].get(q)}, judge "
              f"{judged.get(m['item'], {}).get(q)}. {m.get('reason', '')}"
              for m in mine for q in ("language_ok", "grounded", "resolved")
              if q in m and m[q] != earlier[m["item"]].get(q)]  # fmt: skip
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--report", action="store_true", help="only write the report")
    args = p.parse_args()
    if not args.report:
        relabel()
    (REPORTS / "relabel_agreement.md").write_text(text := report())
    print(text)


if __name__ == "__main__":
    main()
