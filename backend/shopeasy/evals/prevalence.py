"""Failure-mode prevalence (plan 13.6, evals book ch3) and the simulator check (13.9), from call traces (free).

`evals/mode_labels.yaml` marks, for every coded call, which modes of `evals/taxonomy.md` it shows (1) and so,
by omission, which it does not (0). This prints the share of calls with each mode, sliced by round, runner,
language, call length, intent and caller type, then how real and simulated calls differ in shape.

    uv run python -m shopeasy.evals.prevalence
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import yaml

from shopeasy.config.settings import REPO_ROOT
from shopeasy.observability.trace import _seconds, load_trace

LABELS = REPO_ROOT / "evals" / "mode_labels.yaml"
SLICES = ("round", "runner", "language", "length", "intent", "caller_type")


def length(customer_turns: int) -> str:
    return (
        "0–1"
        if customer_turns < 2
        else "2–4"
        if customer_turns <= 4
        else "5–9"
        if customer_turns <= 9
        else "10+"
    )


def coded_calls(labels: dict, root: Path = REPO_ROOT) -> list[dict]:
    """One row per coded call: its slices from the trace and the labels, and the set of modes it shows."""
    rows = []
    for c in labels["calls"]:
        t = load_trace(root / c["trace"])
        unknown = set(c.get("modes") or []) - set(labels["modes"])
        assert not unknown, f"{c['trace']}: modes not in the taxonomy: {unknown}"
        turns = max((x["turn"] for x in t["turns"]), default=0)
        words = [len((x["text"] or "").split()) for x in t["turns"] if x["role"] == "customer"]
        rows.append({
            "round": str(c["round"]), "runner": t["runner"], "caller_type": t["caller_type"],
            "language": (t["ended"] or {}).get("language") or "none", "length": length(turns),
            "intent": c["intent"], "modes": set(c.get("modes") or []),
            "turns": turns, "words": sum(words) / max(len(words), 1),
            "seconds": _seconds(t["started_at"], t["turns"][-1]["at"]) if t["turns"] else 0.0,  # not the late verdict
            "interrupted": sum(1 for s in t["steps"] if s["kind"] == "sara_turn" and s["data"].get("interrupted")),
            "brain_turns": len(t["brain_turns"]),
        })  # fmt: skip
    return rows


def prevalence(rows: list[dict], modes: list[str], by: str) -> str:
    """Markdown: one row per mode, one column per value of `by`, each cell "calls with the mode / calls"."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r[by]].append(r)
    cols = sorted(groups)
    out = [f"| mode | all | {' | '.join(cols)} |", "|---|---|" + "---|" * len(cols)]
    for m in modes:
        cells = [f"{sum(m in r['modes'] for r in groups[c])}/{len(groups[c])}" for c in cols]
        out.append(f"| {m} | {sum(m in r['modes'] for r in rows)}/{len(rows)} | {' | '.join(cells)} |")
    return "\n".join(out)


def shape(rows: list[dict]) -> str:
    """Markdown: how calls look per runner (the simulator check: are simulated callers shorter, more cooperative?)."""
    out = ["| runner | calls | customer turns | words per customer turn | call s | Sara cut off | brain turns |",
           "|---|---|---|---|---|---|---|"]  # fmt: skip
    for runner in sorted({r["runner"] for r in rows}):
        g = [r for r in rows if r["runner"] == runner]

        def avg(k: str, g: list[dict] = g) -> float:
            return sum(r[k] for r in g) / len(g)

        out.append(f"| {runner} | {len(g)} | {avg('turns'):.1f} | {avg('words'):.1f} | {avg('seconds'):.0f} | "
                   f"{avg('interrupted'):.1f} | {avg('brain_turns'):.1f} |")  # fmt: skip
    return "\n".join(out)


def main() -> None:
    labels = yaml.safe_load(LABELS.read_text())
    rows = coded_calls(labels)
    for by in SLICES:
        print(f"\n### By {by.replace('_', ' ')}\n\n{prevalence(rows, labels['modes'], by)}")
    print(f"\n### Shape of the calls\n\n{shape(rows)}")


if __name__ == "__main__":
    main()
