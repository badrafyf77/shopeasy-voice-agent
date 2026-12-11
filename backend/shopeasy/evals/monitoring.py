"""Score finished real calls from their existing traces, outside the Live session."""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import json
import logging
from collections import deque
from datetime import datetime
from pathlib import Path
from statistics import median

from shopeasy.config import load_settings
from shopeasy.core.gate import OutputGate
from shopeasy.evals import measure
from shopeasy.evals.deploy_gate import load_config
from shopeasy.evals.rates import corrected
from shopeasy.observability.events import EventBus, Observer
from shopeasy.observability.trace import load_trace
from shopeasy.shop.seed_data import LAST_NAMES

log = logging.getLogger(__name__)
CODE = (*measure.CODE, "stage checks")
JUDGES = ("session_success", "answers_alone", "contradicts_itself")
BATCH_SIZE = 50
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


def _metric(name: str, traces: list[dict], threshold: float) -> dict:
    scores = [t["monitoring"][name] for t in traces if name in t["monitoring"]]
    model = measure.model_of(name) if name in JUDGES and scores else None
    scores = [score for score in scores if score["model"] == model]
    pairs = []
    if model and scores:
        try:
            pairs = measure.test_pairs(name)
        except (OSError, ValueError):
            log.warning("Missing calibration data for %s", name)
    rate = corrected(pairs, [score["fail"] for score in scores])
    high = rate.get("high")
    return {"mode": name, **rate, "model": model, "threshold": threshold,
            "calibrated": bool(pairs) if model else None,
            "alert": high is not None and high > threshold + 1e-9}  # fmt: skip


def snapshot(log_dir: Path, limit: int) -> dict:
    traces = completed_calls(log_dir)[-limit:]
    thresholds = load_config()[1]["modes"]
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
                                   "reason": data.get("kind")})  # fmt: skip
    except FileNotFoundError:
        pass
    return {
        "calls": len(traces),
        "evaluators": [_metric(name, traces, thresholds[name]["max"]) for name in ONLINE],
        "product": _product(traces),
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
            await self._score_missing(calls, CODE)
            for name in self.judges:
                try:
                    await self._score_missing(calls, (name,), judge=name)
                except (Exception, SystemExit):
                    log.exception("Monitoring judge %s failed. Missing results will be retried.", name)

    async def _score_missing(self, calls: list[dict], modes: tuple[str, ...], *, judge: str | None = None):
        missing = [trace for trace in calls if set(modes) - trace["monitoring"].keys()]
        if not missing:
            return
        model = measure.model_of(judge) if judge else None
        for first in range(0, len(missing), BATCH_SIZE):
            batch = missing[first : first + BATCH_SIZE]
            verdicts, notes, _ = await measure.evaluate(
                batch, judged=(judge,) if judge else (), batch=bool(judge)
            )
            for trace in batch:
                cid = trace["call_id"]
                scores = {
                    name: {"fail": verdicts[name][cid], "model": model}
                    for name in modes
                    if name not in trace["monitoring"] and cid in verdicts.get(name, {})
                }
                if scores and (self.log_dir / "calls" / f"{cid}.jsonl").is_file():
                    evidence = [note.removeprefix(f"- {cid} ") for note in notes
                                if note.startswith(f"- {cid} {judge + ':' if judge else ''}")]  # fmt: skip
                    self.observer.emit(cid, "monitor_score", {"scores": scores, "evidence": evidence})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judges", action="store_true", help="include paid judge scoring")
    args = parser.parse_args()
    settings = load_settings()
    gate = OutputGate.from_limits(settings.limits, known_names=LAST_NAMES)
    observer = Observer(EventBus(), settings.log_dir, mask=lambda text: gate.mask(text)[0])
    worker = Worker(settings.log_dir, observer, judges=JUDGES if args.judges else ())
    asyncio.run(worker.score())


if __name__ == "__main__":
    main()
