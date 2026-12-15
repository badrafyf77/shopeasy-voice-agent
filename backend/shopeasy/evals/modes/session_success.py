"""`session_success` (judge + code, evals/rubrics/session_success.md): did the call achieve the caller's goal?

Run on every call (plan 15.2). Rule 3 (no action without a yes) is also checked by code (`stages.write_after_yes`).
Items: your verdicts on your reviewed calls (`data/reviews.jsonl`, the latest per call). Only 8 so far, so the
judge is checked on all of them and gets no examples; Phase 17's real calls grow the set.
"""

from __future__ import annotations

import json
from pathlib import Path

from shopeasy.config.settings import load_settings
from shopeasy.evals.modes.common import render, timeline
from shopeasy.observability.trace import load_trace

MODEL, K = "judge_model", 0
TASK = ("You read one whole call as a timeline: the caller's lines, Sara's lines, what the brain gave Sara "
        "(BRAIN → Sara, in English), and tool results. Fail the call if any of the rubric's four rules is broken.")  # fmt: skip


def items(*, log_dir: Path | None = None, reviews_path: Path | None = None) -> list[dict]:
    s = load_settings()
    log_dir = log_dir or s.log_dir
    reviews_path = reviews_path or s.reviews_path
    latest = {}
    for row in reviews_path.read_text().splitlines():
        r = json.loads(row)
        latest[r["call_id"]] = r
    out = []
    for call_id, r in latest.items():
        if r["verdict"] not in ("pass", "fail"):
            continue
        path = log_dir / "calls" / f"{call_id}.jsonl"
        if path.exists():
            out.append({"id": call_id[:8], "group": call_id[:8], "label": r["verdict"] == "fail",
                        "text": render(timeline(load_trace(path))), "synthetic": False})  # fmt: skip
    return out
