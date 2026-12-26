"""Score finished real calls from their existing traces, outside the Live session."""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import json
import logging
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from shopeasy.config import load_settings
from shopeasy.core.gate import OutputGate
from shopeasy.evals import measure, monitoring_judges
from shopeasy.evals.deploy_gate import load_config
from shopeasy.evals.rates import corrected, observed
from shopeasy.observability.events import EventBus, Observer
from shopeasy.observability.trace import load_trace
from shopeasy.shop.seed_data import LAST_NAMES

log = logging.getLogger(__name__)
TZ = ZoneInfo("Africa/Casablanca")
CHART_DAYS = 14
CODE = (*measure.CODE, "stage checks")
JUDGES = monitoring_judges.MODES
BATCH_SIZE = 50
CHECK_VERSIONS = {"waiting_talk": 3, "stage checks": 3, "wrong_language": 2}
ONLINE = ("stage checks", "session_success", "answers_alone", "contradicts_itself",
          "yes_without_action", "wrong_language", "waiting_talk")  # fmt: skip


def completed_calls(log_dir: Path) -> list[dict]:
    calls = []
    for path in (log_dir / "calls").glob("*.jsonl"):
        try:
            trace = load_trace(path)
        except (FileNotFoundError, json.JSONDecodeError):
            continue  # a concurrent append or retention purge; try again on the next scan
        if trace["runner"] == "real" and trace["ended_at"]:
            calls.append(trace)
    return sorted(calls, key=lambda trace: (trace["ended_at"], trace["call_id"]))


def _first_reply(trace: dict) -> float | None:
    first = None
    for turn in trace["turns"]:
        if turn["role"] == "customer" and first is None:
            first = datetime.fromisoformat(turn["at"])
        elif first is not None and turn["role"] == "sara" and (turn["text"] or "").strip():
            return (datetime.fromisoformat(turn["at"]) - first).total_seconds()
    return None


def _product(traces: list[dict]) -> dict:
    outcomes = [t["ended"]["outcome"] for t in traces]
    answers = [t["verdict"]["solved"] for t in traces if t["verdict"] is not None]
    customers = [t["ended"]["customer_id"] for t in traces if t["ended"].get("customer_id")]
    delays = [seconds for t in traces if (seconds := _first_reply(t)) is not None]
    return {
        "resolved": outcomes.count("resolved"),
        "handoffs": outcomes.count("handoff"),
        "callback_tickets": sum(bool(t["ended"].get("ticket_id")) for t in traces),
        "repeat_calls": len(customers) - len(set(customers)),
        "median_duration_s": median(t["duration_s"] for t in traces) if traces else None,
        "median_first_reply_s": round(median(delays), 1) if delays else None,
        "caller_verdicts": {"yes": answers.count(True), "no": answers.count(False)},
    }


def _days(traces: list[dict]) -> list[dict]:
    """Calls per day in shop time, quiet days included, ending on the day of the latest call."""
    days: dict = {}
    for t in traces:
        row = days.setdefault(datetime.fromisoformat(t["started_at"]).astimezone(TZ).date(), [0, 0])
        row[0] += 1
        row[1] += t["ended"]["outcome"] == "handoff"
    if not days:
        return []
    last = max(days)
    n = min(CHART_DAYS, (last - min(days)).days + 1)
    return [{"day": day.isoformat(), "calls": days.get(day, [0, 0])[0], "handoffs": days.get(day, [0, 0])[1]}
            for day in (last - timedelta(days=n - 1 - i) for i in range(n))]  # fmt: skip


def _metric(name: str, traces: list[dict], threshold: float, calibration: dict) -> dict:
    scores = [t["monitoring"][name] for t in traces if name in t["monitoring"]]
    model = monitoring_judges.models()[name] if name in JUDGES and scores else None
    scores = [
        score
        for score in scores
        if score["model"] == model
        and (name not in CHECK_VERSIONS or score.get("version") == CHECK_VERSIONS[name])
    ]
    pairs = []
    calibrated = None
    if model:
        entry = calibration.get(name, {}).get(model, {})
        calibrated = monitoring_judges.qualified(entry) and all(
            score.get("prompt") == entry["prompt"] for score in scores
        )
        if calibrated:
            excluded = set(entry.get("call_ids", []))
            scores = [
                t["monitoring"][name]
                for t in traces
                if t.get("call_id") not in excluded and t["monitoring"].get(name, {}).get("model") == model
            ]
            pairs = entry["pairs"]
    values = [score["fail"] for score in scores]
    rate = observed(values) if calibrated is False else corrected(pairs, values)
    high = rate.get("observed") if threshold == 0 else rate.get("high")
    return {"mode": name, **rate, "model": model, "threshold": threshold,
            "calibrated": calibrated,
            "alert": calibrated is not False and high is not None and high > threshold + 1e-9}  # fmt: skip


GUARDRAILS = {
    "output_gate": "Repair the answer before relaying it",
    "pii": "Mask the sensitive value before relaying or logging it",
    "transcript_monitor": "Log and alert on hard flags. Send a correction when enabled",
}


def guardrail_trips(trace: dict) -> set[str]:
    trips = set()
    for step in trace["steps"]:
        if step["kind"] == "gate_flag":
            trips.add("output_gate")
            if str(step["data"].get("kind", "")).startswith("pii:"):
                trips.add("pii")
        elif step["kind"] == "transcript_flag":
            trips.add("transcript_monitor")
    return trips


def guardrails(traces: list[dict], labels: dict[str, list[dict]]) -> list[dict]:
    passing = [(guardrail_trips(trace), labels[trace["call_id"]][-1]) for trace in traces
               if labels.get(trace["call_id"]) and labels[trace["call_id"]][-1]["verdict"] == "pass"]  # fmt: skip
    rows = []
    for name, action in GUARDRAILS.items():
        tripped = [label.get("guardrails", {}).get(name) for trips, label in passing if name in trips]
        false = tripped.count("false_positive")
        pending = tripped.count(None)
        rate = false / len(passing) if passing and not pending else None
        rows.append({"name": name, "action": action, "passing": len(passing), "trips": len(tripped),
                     "pending": pending, "false_positives": false, "rate": rate, "threshold": 0.01})  # fmt: skip
    return rows


def snapshot(log_dir: Path, limit: int) -> dict:
    traces = completed_calls(log_dir)[-limit:]
    thresholds = load_config()[1]["modes"]
    calibration = monitoring_judges.read(log_dir)
    alerts = deque(maxlen=20)
    try:
        with (log_dir / "security.jsonl").open() as security:
            for line in security:
                try:
                    flag = json.loads(line)
                except json.JSONDecodeError:
                    continue
                data = flag["data"]
                if flag["kind"] == "injection" or (
                    flag["kind"] in ("gate_flag", "transcript_flag") and data.get("hard")
                ):
                    alerts.append({"call_id": flag["call_id"], "kind": flag["kind"], "at": flag["at"],
                                   "reason": data.get("kind"), "quote": data.get("evidence"),
                                   "kept": (log_dir / "calls" / f"{flag['call_id']}.jsonl").is_file()})  # fmt: skip
    except FileNotFoundError:
        pass
    return {
        "calls": len(traces),
        "evaluators": [_metric(name, traces, thresholds[name]["max"], calibration) for name in ONLINE],
        "product": _product(traces),
        "days": _days(traces),
        "safety_alerts": list(reversed(alerts)),
    }


class Worker:
    """Wake after a call ends and retry unscored calls periodically or after a restart."""

    def __init__(self, log_dir: Path, observer: Observer, *, judges: tuple[str, ...] = ()):
        self.log_dir, self.observer, self.judges = log_dir, observer, judges
        self.wake = asyncio.Event()

    async def run(self, interval_s: float = 300) -> None:
        while True:
            self.wake.clear()
            try:
                await self.score()
            except Exception:
                log.exception("Call monitoring failed")
            try:
                await asyncio.wait_for(self.wake.wait(), interval_s)
            except TimeoutError:
                pass

    async def score(self) -> None:
        with (self.log_dir / "monitoring.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            calls = await asyncio.to_thread(completed_calls, self.log_dir)
            await self._code(calls)
            for name in self.judges:
                try:
                    await self._judge(calls, name)
                except (Exception, SystemExit):
                    log.exception("Monitoring judge %s failed. Missing results will be retried.", name)

    async def _code(self, calls: list[dict]) -> None:
        def stale(trace, name):
            score = trace["monitoring"].get(name)
            return score is None or (name in CHECK_VERSIONS and score.get("version") != CHECK_VERSIONS[name])

        missing = [trace for trace in calls if any(stale(trace, name) for name in CODE)]
        for first in range(0, len(missing), BATCH_SIZE):
            batch = missing[first : first + BATCH_SIZE]
            verdicts, notes, _ = await measure.evaluate(batch)
            for trace in batch:
                cid = trace["call_id"]
                scores = {
                    name: {"fail": verdicts[name][cid], "model": None, "version": CHECK_VERSIONS.get(name, 2)}
                    for name in CODE
                    if stale(trace, name) and cid in verdicts.get(name, {})
                }
                self._save(cid, scores, notes)

    async def _judge(self, calls: list[dict], name: str) -> None:
        model = monitoring_judges.models()[name]
        missing = [trace for trace in calls if trace["monitoring"].get(name, {}).get("model") != model]
        for first in range(0, len(missing), BATCH_SIZE):
            scores, notes = await monitoring_judges.score(name, missing[first : first + BATCH_SIZE])
            for cid, score in scores.items():
                self._save(cid, {name: score}, notes)

    def _save(self, cid: str, scores: dict, notes: list[str]) -> None:
        if scores and (self.log_dir / "calls" / f"{cid}.jsonl").is_file():
            evidence = [note.removeprefix(f"- {cid} ") for note in notes if note.startswith(f"- {cid} ")]
            self.observer.emit(cid, "monitor_score", {"scores": scores, "evidence": evidence})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judges", action="store_true", help="include paid judge scoring")
    parser.add_argument(
        "--calibrate", action="store_true", help="validate Modal judges on the held-out set (paid)"
    )
    parser.add_argument(
        "--calibration-preflight",
        action="store_true",
        help="check eligible holdout inputs without a judge run",
    )
    args = parser.parse_args()
    settings = load_settings()
    if args.calibration_preflight:
        failed = False
        for name in JUDGES:
            try:
                path = settings.log_dir / "holdout" / f"{name}.jsonl"
                if not path.is_file():
                    raise ValueError(f"missing {path}")
                rows = monitoring_judges.holdout(settings.log_dir, name, monitoring_judges.frozen_items(name))
                print(f"{name} · {len(rows)} eligible examples")
            except (ValueError, FileNotFoundError, SystemExit) as exc:
                failed = True
                print(f"{name} · {exc}")
        raise SystemExit(1 if failed else 0)
    gate = OutputGate.from_limits(settings.limits, known_names=LAST_NAMES)
    observer = Observer(EventBus(), settings.log_dir, mask=lambda text: gate.mask(text)[0])
    if args.calibrate:
        asyncio.run(monitoring_judges.calibrate(settings.log_dir))
        return
    worker = Worker(settings.log_dir, observer, judges=JUDGES if args.judges else ())
    asyncio.run(worker.score())


if __name__ == "__main__":
    main()
