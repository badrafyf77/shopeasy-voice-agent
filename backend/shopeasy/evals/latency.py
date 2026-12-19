"""Summarize server-observed call timings from a directory of JSONL traces."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median


def timings(paths: list[Path]) -> dict:
    samples: dict[str, list[float]] = defaultdict(list)
    outcomes: dict[str, int] = defaultdict(int)
    completed = 0

    def elapsed(metric: str, start: datetime | None, end: datetime) -> None:
        if start is not None and end >= start:
            samples[metric].append(round((end - start).total_seconds(), 3))

    for path in paths:
        events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        started = None
        lookups = {}
        results = {}
        caller_turns = {}
        turn = 0
        for event in events:
            at = datetime.fromisoformat(event["at"])
            kind, data = event["kind"], event.get("data", {})
            request = data.get("request_id")
            if kind == "call_ended":
                completed += 1
                break
            if kind == "call_started":
                started = at
            elif kind == "greeting_sent":
                elapsed("call_to_greeting_sent", started, at)
            elif kind == "transcript" and data.get("role") == "customer":
                turn += 1
                caller_turns[turn] = at
            elif kind == "lookup_started" and request:
                lookups[request] = at
            elif kind == "lookup_progress_sent":
                elapsed("lookup_to_progress_sent", lookups.get(request), at)
            elif kind == "tool_call" and data.get("tool") == "ask_brain" and request in lookups:
                elapsed("lookup_to_result", lookups.pop(request), at)
                outcomes[data["status"]] += 1
                if data["status"] == "answered":
                    results[data["origin_turn"]] = at
            elif kind == "reply_audio_sent":
                origin = data["origin_turn"]
                elapsed("transcript_to_reply_audio_sent", caller_turns.pop(origin, None), at)
                elapsed("result_to_reply_audio_sent", results.pop(origin, None), at)
    return {
        "calls": len(paths),
        "completed": completed,
        "lookup_outcomes": dict(sorted(outcomes.items())),
        "timings_s": {
            key: {"n": len(values), "median": round(median(values), 3), "max": max(values)}
            for key, values in sorted(samples.items())
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("calls", type=Path, help="directory containing call JSONL traces")
    args = parser.parse_args()
    paths = sorted(args.calls.glob("*.jsonl"))
    if not paths:
        parser.error(f"no call traces in {args.calls}")
    print(json.dumps(timings(paths), indent=2))


if __name__ == "__main__":
    main()
