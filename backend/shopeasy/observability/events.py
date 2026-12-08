"""Observability: one `emit()` feeds the agent-brain panel (event bus), the per-call JSONL log and,
for guardrail triggers, the security log (book G9). Text is PII-masked before it is written."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

Mask = Callable[[str], str]


class Event(BaseModel):
    call_id: str
    kind: str  # call_started · identity · tool_call · gate_flag · transcript_flag · limit · call_ended …
    data: dict[str, Any] = {}
    at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EventBus:
    """In-process pub/sub per call for the UI. Slow subscribers lose events instead of blocking the call."""

    def __init__(self, queue_size: int = 200):
        self._subs: dict[str, set[asyncio.Queue[Event]]] = {}
        self._size = queue_size

    def publish(self, event: Event) -> None:
        for q in self._subs.get(event.call_id, ()):
            if q.full():
                q.get_nowait()  # drop the oldest
            q.put_nowait(event)

    @asynccontextmanager
    async def subscribe(self, call_id: str) -> AsyncIterator[asyncio.Queue[Event]]:
        q: asyncio.Queue[Event] = asyncio.Queue(self._size)
        self._subs.setdefault(call_id, set()).add(q)
        try:
            yield q
        finally:
            self._subs[call_id].discard(q)
            if not self._subs[call_id]:
                del self._subs[call_id]


def _masked(value: Any, mask: Mask) -> Any:
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {k: _masked(v, mask) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_masked(v, mask) for v in value]
    return value


class Observer:
    def __init__(self, bus: EventBus, log_dir: Path, mask: Mask = lambda s: s):
        self.bus, self._dir, self._mask = bus, Path(log_dir), mask
        (self._dir / "calls").mkdir(parents=True, exist_ok=True)

    def emit(self, call_id: str, kind: str, data: dict | None = None, *, security: bool = False) -> Event:
        event = Event(call_id=call_id, kind=kind, data=_masked(data or {}, self._mask))
        line = event.model_dump_json() + "\n"
        with open(self._dir / "calls" / f"{_safe(call_id)}.jsonl", "a") as f:
            f.write(line)
        if security:
            with open(self._dir / "security.jsonl", "a") as f:
                f.write(line)
        self.bus.publish(event)
        return event


def purge_expired(
    log_dir: Path,
    days: int,
    now: datetime | None = None,
    audio_dir: Path | None = None,
    keep: frozenset[str] = frozenset(),
) -> int:
    """Retention (ARCHITECTURE §8): delete call logs and call audio older than `days` and drop older
    security-log lines. Calls in `keep` (the ones you labelled) stay until you delete them (Phase 13).
    Returns how many call logs were deleted."""
    cutoff = (now or datetime.now(UTC)) - timedelta(days=days)
    deleted = 0
    for path in Path(log_dir, "calls").glob("*.jsonl"):
        old = datetime.fromtimestamp(path.stat().st_mtime, UTC) < cutoff  # mtime = the call's last event
        if old and path.stem not in keep:
            path.unlink()
            deleted += 1
    for path in Path(audio_dir).glob("*.wav") if audio_dir else ():
        if datetime.fromtimestamp(path.stat().st_mtime, UTC) < cutoff and path.stem not in keep:
            path.unlink()
    security = Path(log_dir, "security.jsonl")
    if security.exists():
        lines = security.read_text().splitlines(keepends=True)
        kept = [line for line in lines if Event.model_validate_json(line).at >= cutoff]
        if len(kept) < len(lines):
            tmp = security.with_suffix(".tmp")
            tmp.write_text("".join(kept))
            tmp.replace(security)  # atomic: a crash never leaves a half-written log
    return deleted


def _safe(call_id: str) -> str:
    return "".join(c for c in call_id if c.isalnum() or c in "-_")[:64] or "unknown"


# --- MLflow: autolog for the brain (DSPy + LangGraph), manual spans for the Live side --------------

_tracing = {"on": False}


def enable_tracing(tracking_uri: str, experiment: str = "shopeasy-calls") -> None:
    """Call once at startup, before any `dspy.context(...)`: autolog adds a global DSPy callback that a
    context opened earlier would hide (decision 0001)."""
    import mlflow

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment)
    mlflow.dspy.autolog()  # book H1; compile/eval logging is configured by the optimizer runs (Phase 4)
    mlflow.langchain.autolog()  # LangGraph nodes
    _tracing["on"] = True


def disable_tracing() -> None:
    import mlflow

    mlflow.dspy.autolog(disable=True)
    mlflow.langchain.autolog(disable=True)
    _tracing["on"] = False


@contextmanager
def span(name: str, **attributes: Any):
    """An MLflow span when tracing is enabled, otherwise nothing (tests, offline dev)."""
    if not _tracing["on"]:
        yield None
        return
    import mlflow

    with mlflow.start_span(name=name) as s:
        s.set_attributes(
            {k: json.dumps(v) if isinstance(v, dict | list) else v for k, v in attributes.items()}
        )
        yield s
