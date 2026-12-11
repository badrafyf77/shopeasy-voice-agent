"""Daily sampling and the manager's persistent review-queue notification."""

from __future__ import annotations

import asyncio
import fcntl
import json
import logging
import random
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from shopeasy.evals.monitoring import CODE, JUDGES, completed_calls

log = logging.getLogger(__name__)
TZ = ZoneInfo("Africa/Casablanca")
NOTICE = "review-queue.json"
ACTIONS = "review-actions.jsonl"


def load_labels(path: Path) -> dict[str, list[dict]]:
    labels: dict[str, list[dict]] = {}
    try:
        with path.open() as file:
            for line in file:
                if line.strip():
                    label = json.loads(line)
                    labels.setdefault(label["call_id"], []).append(label)
    except FileNotFoundError:
        pass
    return labels


def _sample_kind(trace: dict) -> str:
    if any(flag.get("hard") or flag["kind"] == "injection" for flag in trace["flags"]):
        return "safety"
    scores = trace["monitoring"]
    code = [scores[name]["fail"] for name in CODE if name in scores]
    judge = [scores[name]["fail"] for name in JUDGES if name in scores]
    if (code and judge and any(code) != any(judge)) or (judge and any(judge) != all(judge)):
        return "uncertain"
    if (
        any(code)
        or any(judge)
        or trace["flags"]
        or (trace["verdict"] or {}).get("solved") is False
        or trace["ended"].get("outcome") == "hung_up"
        or any(t.get("repeated") for t in trace["turns"])
    ):
        return "failure"
    return "all"


def select_calls(
    traces: list[dict], labels: dict[str, list[dict]], now: datetime, size: int = 20
) -> list[dict]:
    pending = [dict(call_id=t["call_id"], sample=_sample_kind(t))
               for t in sorted(traces, key=lambda t: (t["ended_at"], t["call_id"]), reverse=True)
               if t["call_id"] not in labels]  # fmt: skip
    safety = [row for row in pending if row["sample"] == "safety"]
    ordinary = [row for row in pending if row["sample"] != "safety"]
    if len(pending) <= size:
        return safety + ordinary
    random_count = max(1, round(size * 0.2))
    sampled = random.Random(now.date().isoformat()).sample(ordinary, min(random_count, len(ordinary)))
    pool = [row for row in ordinary if row not in sampled]
    failures = [row for row in pool if row["sample"] == "failure"][: round(size * 0.5)]
    uncertain = [row for row in pool if row["sample"] == "uncertain"][: round(size * 0.3)]
    chosen = failures + uncertain
    remaining = [row for row in pool if row not in chosen][: max(0, size - len(chosen) - len(sampled))]
    return safety + chosen + remaining + [{**row, "sample": "random"} for row in sampled]


def refresh(log_dir: Path, reviews_path: Path, now: datetime) -> dict:
    rows = select_calls(completed_calls(log_dir), load_labels(reviews_path), now)
    notice = {"day": now.date().isoformat(), "at": now.isoformat(), "items": rows}
    with NamedTemporaryFile("w", dir=log_dir, delete=False) as file:
        json.dump(notice, file)
    Path(file.name).replace(log_dir / NOTICE)
    return notice


def latest(log_dir: Path) -> dict | None:
    try:
        return json.loads((log_dir / NOTICE).read_text())
    except FileNotFoundError:
        return None


def actions(log_dir: Path, call_id: str) -> list[dict]:
    try:
        with (log_dir / ACTIONS).open() as file:
            fcntl.flock(file, fcntl.LOCK_SH)
            return [row for line in file if (row := json.loads(line))["call_id"] == call_id]
    except FileNotFoundError:
        return []


def add_action(log_dir: Path, call_id: str, action: str, label: dict | None, note: str) -> dict:
    """Keep raw calls in the trace store. Candidates carry only the call id and review context."""
    with (log_dir / ACTIONS).open("a+") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        file.seek(0)
        rows = [json.loads(line) for line in file]
        if prior := next((r for r in rows if r["call_id"] == call_id and r["action"] == action), None):
            return prior
        row = {"call_id": call_id, "action": action, "note": note, "at": datetime.now(TZ).isoformat(),
               "review_at": label["at"] if label else None}  # fmt: skip
        if action == "judge":
            by_split = dict.fromkeys(("train", "dev", "test"), 0)
            row["verdict"] = label["verdict"]
            for prior in rows:
                if prior.get("split") in by_split and prior.get("verdict") == row["verdict"]:
                    by_split[prior["split"]] += 1
            row["split"] = min(by_split, key=by_split.__getitem__)
        file.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


async def run_daily(log_dir: Path, reviews_path: Path) -> None:
    while True:
        now = datetime.now(TZ)
        try:
            notice = latest(log_dir)
            if notice is None or (now.hour >= 9 and notice["day"] != now.date().isoformat()):
                await asyncio.to_thread(refresh, log_dir, reviews_path, now)
        except Exception:
            log.exception("Daily review queue refresh failed")
        await asyncio.sleep(60)
