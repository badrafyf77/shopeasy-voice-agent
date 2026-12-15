"""Offline inventory of call evidence. Run from the repository root with uv run python scripts/audit_analysis.py."""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml


def inspect(path):
    events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    kinds = Counter(e["kind"] for e in events)
    start = next((e["data"] for e in events if e["kind"] == "call_started"), {})
    runner = start.get("runner", "legacy")
    counts = Counter(files=1)
    counts["bad_boundary"] = int(kinds["call_started"] != 1 or kinds["call_ended"] != 1)
    counts["id_mismatch"] = int(any(e["call_id"] != path.stem for e in events))
    counts["no_customer"] = int(
        not any(e["kind"] == "transcript" and e["data"].get("role") == "customer" for e in events)
    )
    ended = False
    for event in events:
        kind, data = event["kind"], event["data"]
        if kind == "call_ended":
            ended = True
        if ended and kind in ("tool_call", "brain_turn", "transcript", "brain_step"):
            counts["late_work"] = 1
        if kind == "brain_turn":
            counts["brain_turns"] += 1
            before = (data.get("brain_answer") or {}).get("say") or ""
            after = (data.get("answer") or {}).get("say") or ""
            if before and before != after:
                counts["changed_say"] += 1
                if re.search(r"call you back|callback", before, re.I) and not re.search(
                    r"call you back|callback", after, re.I
                ):
                    counts["callback_removed_from_say"] += 1
            for call in data.get("shop_calls", []):
                if len(call.get("output") or "") == 1000:
                    counts["at_cap"] += 1
        if kind == "waiting_line" and not data.get("language"):
            counts["wait_language_missing"] += 1
        if kind == "audio_saved" and runner == "real":
            counts["recordings"] += 1
            if not (Path("data/call-audio") / data["file"]).is_file():
                counts["missing_recording"] += 1
    return runner, counts


def main():
    labels = yaml.safe_load(Path("evals/mode_labels.yaml").read_text())
    coded = {Path(c["trace"]) for c in labels["calls"]}
    paths = set(Path("evals/reports").glob("**/calls/*.jsonl"))
    for directory in ("calls", "calls-old"):
        paths.update((Path("data/logs") / directory).glob("*.jsonl"))
    totals = defaultdict(Counter)
    for path in sorted(paths):
        try:
            runner, counts = inspect(path)
        except (ValueError, KeyError, TypeError, OSError) as error:
            print("Unreadable", path, type(error).__name__)
            continue
        totals[runner].update(counts)
        if path in coded:
            totals["coded subset"].update(counts)
    print("Missing labeled paths", len(coded - paths))
    print("Duplicate label rows", len(labels["calls"]) - len(coded))
    reviews = Path("data/reviews.jsonl")
    if reviews.exists():
        rows = [json.loads(line) for line in reviews.read_text().splitlines() if line.strip()]
        latest = {row["call_id"]: row["verdict"] for row in rows}
        print("Review rows", len(rows), "last per call", dict(Counter(latest.values())))
    for runner, counts in sorted(totals.items()):
        print(runner, dict(counts))


if __name__ == "__main__":
    main()
