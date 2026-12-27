"""Manager API: the refund approval queue (a decision resumes the durable refund
workflow), handoff tickets, the call dashboard, and the call records (each call's trace and audio, your
Pass/Fail/Defer labels). Admin token only; v1 is local-only (ARCHITECTURE §8)."""

from __future__ import annotations

import hmac
import json
import logging
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from shopeasy.config import settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.core.gateway import ShopToolError
from shopeasy.core.refunds import RefundNotWaiting
from shopeasy.evals import monitoring, review_queue, versions
from shopeasy.live.recording import line_starts, loudness, reply_waits
from shopeasy.observability.trace import load_trace


def require_admin(authorization: Annotated[str, Header()] = "") -> None:
    token = settings.admin_token
    if not token or not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "admin token required")


log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/manager", dependencies=[Depends(require_admin)])
RefundId = Annotated[str, Path(pattern=r"^RF-[0-9A-Za-z-]{1,24}$")]  # RF-1A2B3C4D, seed: RF-100012-1

TicketId = Annotated[str, Path(pattern=r"^TK-[0-9A-Za-z-]{1,24}$")]


class Decision(BaseModel):
    approve: bool


@router.get("/monitoring")
def call_monitoring(limit: Annotated[int, Query(ge=1, le=500)] = 100, version: str = "") -> dict:
    return monitoring.snapshot(settings.log_dir, limit, settings.call_audio_dir, _version(version))


@router.get("/versions")
def sara_versions() -> dict:
    return {"versions": versions.listed(settings.log_dir)}


def _version(wanted: str) -> str:
    """The `version` filter: "" for all, "latest", or a fingerprint. "latest" is read on each request, so an
    open page follows a restart with a new Sara."""
    return versions.latest(settings.log_dir) if wanted == "latest" else wanted


def _picks() -> dict[str, str]:
    """The calls suggested for review today, best first: call id → why it was picked."""
    now = datetime.now(review_queue.TZ)
    labels = _labels()
    traces = monitoring.completed_calls(settings.log_dir)
    notice = review_queue.latest(settings.log_dir)
    pending = {t["call_id"] for t in traces if t["call_id"] not in labels}
    items = (
        review_queue.select_calls(traces, labels, now)
        if notice is None or len(pending) <= 20
        else [item for item in notice["items"] if item["call_id"] in pending]
    )
    return {item["call_id"]: item["sample"] for item in items}


@router.get("/refunds")
async def pending_refunds(request: Request) -> dict:
    """Refunds that need the manager: waiting for a decision, then approved ones that were never paid."""
    refunds = request.app.state.gateway.list_refunds
    return {"refunds": [*await refunds("pending_approval"), *await refunds("approved")]}


@router.post("/refunds/{refund_id}/decision")
async def decide_refund(refund_id: RefundId, decision: Decision, request: Request) -> dict:
    try:
        refund = await request.app.state.refunds.decide(refund_id, decision.approve, "manager")
    except RefundNotWaiting as e:
        raise HTTPException(409, str(e)) from e
    except ShopToolError as e:
        raise HTTPException(404 if e.code == "refund_not_found" else 409, e.code) from e
    except Exception as e:  # the shop was unreachable: the same click finishes what is left
        log.exception("refund decision not finished for %s", refund_id)
        raise HTTPException(502, "The refund is not finished. Try again.") from e
    return {"refund": refund}


@router.get("/tickets")
async def open_tickets(request: Request) -> dict:
    """Handoff tickets waiting for a person to call back, newest first."""
    return {"tickets": await request.app.state.gateway.list_tickets("open")}


@router.post("/tickets/{ticket_id}/close")
async def close_ticket(ticket_id: TicketId, request: Request) -> dict:
    """A person called the customer back."""
    try:
        return await request.app.state.gateway.close_ticket(ticket_id)
    except ShopToolError as e:
        raise HTTPException(404 if e.code == "ticket_not_found" else 409, e.code) from e


# --- call review ------------------------------------------------------------

CallId = Annotated[str, Path(pattern=r"^[0-9A-Za-z_-]{1,64}$")]
RUBRICS = REPO_ROOT / "evals" / "rubrics"


def failure_modes() -> list[str]:
    """The failure tags: one per rubric file. Session success is the verdict itself, not a tag."""
    return sorted(p.stem for p in RUBRICS.glob("*.md") if p.stem not in ("README", "session_success"))


class Label(BaseModel):
    """One review of a call. Fail needs a note; the turn where it broke is optional. `modes` are
    the failure tags (a mode with at least one instance in the call), on a Pass too: style modes do not fail the
    session (evals/rubrics/session_success.md)."""

    verdict: Literal["pass", "fail", "defer"]
    note: str = Field("", max_length=2000)
    broke_turn: int | None = Field(None, ge=0)
    modes: list[str] = Field(default_factory=list, max_length=32)

    @model_validator(mode="after")
    def _fail_has_note(self) -> Label:
        if self.verdict == "fail" and not self.note.strip():
            raise ValueError("a Fail needs a note")
        if unknown := set(self.modes) - set(failure_modes()):
            raise ValueError(f"unknown failure modes: {sorted(unknown)}")
        return self


def _labels() -> dict[str, list[dict]]:
    """Every label, oldest first per call. The file is append-only: an edit is a new line, so the history
    stays (your idea of "correct" changes as you see more calls)."""
    return review_queue.load_labels(settings.reviews_path)


def _trace_path(call_id: str):
    path = settings.log_dir / "calls" / f"{call_id}.jsonl"
    if not path.is_file():
        raise HTTPException(404, "no such call")
    return path


@router.get("/calls")
def calls(
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    language: str = "",
    failure_tag: str = "",
    length: Literal["", "short", "medium", "long"] = "",
    queue: bool = False,
    version: str = "",
) -> dict:
    """Recorded calls, newest first, with their latest label; `queue` keeps today's suggested calls, best first.
    shortcut: every trace is parsed per request; index them when calls reach the thousands."""
    labels, out = _labels(), []
    wanted, numbers = _version(version), versions.numbers(settings.log_dir)
    picks = _picks() if queue else {}
    for path in (settings.log_dir / "calls").glob("*.jsonl"):
        if queue and path.stem not in picks:
            continue
        try:
            t = load_trace(path)
        except (FileNotFoundError, json.JSONDecodeError):
            continue
        label = (labels.get(t["call_id"]) or [None])[-1]
        ended, seconds = t["ended"] or {}, t["duration_s"]
        bucket = "short" if seconds < 60 else "medium" if seconds < 180 else "long"
        tags = set((label or {}).get("modes") or []) | {m for m, s in t["monitoring"].items() if s["fail"]}
        if (
            (wanted and t["version"] != wanted)
            or (language and ended.get("language") != language)
            or (length and bucket != length)
            or (failure_tag and failure_tag not in tags)
        ):
            continue
        said = [x["text"] for x in t["turns"] if x["role"] == "customer" and x["text"]]
        out.append({
            "call_id": t["call_id"], "started_at": t["started_at"], "duration_s": seconds,
            "customer": ended.get("customer_id"), "language": ended.get("language"),
            "outcome": ended.get("outcome"), "preview": said[0][:120] if said else "",
            "safety": any(f.get("hard") or f["kind"] == "injection" for f in t["flags"]),
            "verdict": t["verdict"], "label": label, "version": numbers.get(t["version"]),
            "judge_fail": t["monitoring"].get("session_success", {}).get("fail"),  # None: not judged yet
        })  # fmt: skip
    out.sort(key=lambda call: call["started_at"] or "", reverse=True)
    if queue:
        rank = {cid: index for index, cid in enumerate(picks)}
        out.sort(key=lambda call: rank[call["call_id"]])
    return {"calls": out[:limit], "left": sum(1 for c in out if c["label"] is None), "modes": failure_modes()}


@router.get("/calls/{call_id}")
def call_trace(call_id: CallId) -> dict:
    """One call: its trace, how loud each side is over the recording, where each line starts in it, and how long
    the caller waited for each answer."""
    trace = load_trace(_trace_path(call_id))
    sound = loudness(settings.call_audio_dir / f"{call_id}.wav")
    for line, start in zip(trace["turns"], line_starts(trace, sound), strict=True):
        line["start"] = start
    for line, wait in zip(trace["turns"], reply_waits(trace["turns"], sound), strict=True):
        line["wait"] = wait
    return {"trace": trace, "sound": sound, "labels": _labels().get(call_id, [])}


@router.get("/calls/{call_id}/audio")
async def call_audio(call_id: CallId) -> FileResponse:
    path = settings.call_audio_dir / f"{call_id}.wav"
    if not path.is_file():
        raise HTTPException(404, "no audio for this call")
    return FileResponse(path, media_type="audio/wav")


@router.post("/calls/{call_id}/label")
async def label_call(call_id: CallId, label: Label) -> dict:
    _trace_path(call_id)
    entry = {"call_id": call_id, **label.model_dump(), "at": datetime.now(UTC).isoformat()}
    settings.reviews_path.parent.mkdir(parents=True, exist_ok=True)
    with open(settings.reviews_path, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {"label": entry, "labels": _labels().get(call_id, [])}
