"""L4 review (plan 10.2, ARCHITECTURE §5, book ch10 debug order + ch11 failure notes): real calls → the failure
log → new dataset examples. Reads the per-call logs (PII already masked) and writes a review sheet with only
the calls that show a signal, each with its transcript, a failure-log row to fill and a scenario stub.

    uv run python -m shopeasy.evals.review [--days 7]          # → data/reviews/review-<date>.md (gitignored)

The routine (`docs/runbook.md`): read each call, keep the real failures, write their row in
docs/failures/README.md (input, wanted, what went wrong, the corrected answer), add the scenario stub to a
train/val dataset with its gold (never the locked test), run the evals again.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from shopeasy.config import load_settings

# tool results that mean something went wrong for the caller or that Sara tried a step too early
BAD_STATUS = {
    "technical_problem",
    "timeout",
    "failed",
    "unknown_proposal",
    "wait_for_answer",
    "invalid_reason",
}


def signals(events: list[dict]) -> list[str]:
    """What is worth a look in one call, in order."""
    out = []
    for e in events:
        k, d = e["kind"], e.get("data", {})
        if k in ("transcript_flag", "gate_flag"):
            out.append(f"{'HARD ' if d.get('hard') else ''}{k.replace('_flag', '')}: {d.get('kind')}")
        elif k == "injection":
            out.append(f"injection attempt {d.get('attempts')}{' (call ended)' if d.get('end_call') else ''}")
        elif k == "handoff":
            out.append(f"handoff: {d.get('reason')}")
        elif k == "limit":
            out.append(f"limit: {d.get('kind')}")
        elif k == "live_fallback" or (k == "brain_step" and d.get("step") == "fallback"):
            out.append("provider fallback" if k == "brain_step" else "Live fallback model")
        elif k == "tool_call" and (d.get("status") in BAD_STATUS or d.get("offer_human")):
            out.append(
                f"{d.get('tool')}: {d.get('status')}{' (offer a person)' if d.get('offer_human') else ''}"
            )
    return out


def load_calls(log_dir: Path, days: int, now: datetime | None = None) -> list[tuple[str, list[dict]]]:
    since = (now or datetime.now(UTC)) - timedelta(days=days)
    calls = []
    for path in sorted(Path(log_dir, "calls").glob("*.jsonl")):
        events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        if events and datetime.fromisoformat(events[-1]["at"]) >= since:
            calls.append((path.stem, events))
    return calls


def sheet(calls: list[tuple[str, list[dict]]], days: int, today: str) -> str:
    flagged = [(cid, ev, s) for cid, ev in calls if (s := signals(ev))]
    lines = [
        f"# Call review {today} (last {days} days)",
        "",
        f"{len(calls)} calls, {len(flagged)} with a signal. For each real failure: add its row to "
        "docs/failures/README.md, complete the scenario stub (gold tools, facts) in a train/val dataset, rerun "
        "the evals. Not a failure: note why in one line, so the next review skips it.",
        "",
    ]
    for cid, events, sig in flagged:
        turns = [e["data"] for e in events if e["kind"] == "transcript"]
        stub = [{"id": f"real-{cid[:8]}", "language": "TODO", "intent": "TODO",
                 "turns": [{"customer": t["text"], "gold_tools": []} for t in turns if t["role"] == "customer"]}]  # fmt: skip
        lines += [
            f"## Call `{cid}` ({events[0]['at'][:16]})",
            "",
            *[f"- {s}" for s in sig],
            "",
            *[f"> **{t['role']}:** {t['text']}  " for t in turns],
            "",
            f"Failure-log row: `| {today} | real call {cid[:8]} | <category> | <what went wrong> | <fix or open> |`",
            "",
            "```yaml",
            yaml.safe_dump(stub, allow_unicode=True, sort_keys=False).rstrip(),
            "```",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    settings = load_settings()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--log-dir", type=Path, default=settings.log_dir)
    p.add_argument("--out", type=Path, default=settings.log_dir.parent / "reviews")
    args = p.parse_args()
    today = f"{datetime.now(UTC):%Y-%m-%d}"
    calls = load_calls(args.log_dir, args.days)
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out / f"review-{today}.md"
    out.write_text(sheet(calls, args.days, today))
    print(f"{out} · {len(calls)} calls, {sum(bool(signals(e)) for _, e in calls)} to review")


if __name__ == "__main__":
    main()
