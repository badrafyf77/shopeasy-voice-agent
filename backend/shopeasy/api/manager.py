"""Manager API: the refund approval queue (a decision resumes the durable refund
workflow), handoff tickets, security events, the latest eval scores, and the call review page (each call's
trace and audio, your Pass/Fail/Defer labels). Admin token only; v1 is local-only (ARCHITECTURE §8)."""

from __future__ import annotations

import hmac
import json
import logging
import random
import re
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from shopeasy.config import settings
from shopeasy.config.settings import REPO_ROOT
from shopeasy.core.gate import OutputGate
from shopeasy.core.gateway import ShopToolError
from shopeasy.core.refunds import RefundNotWaiting
from shopeasy.evals import agreement, monitoring, review_queue
from shopeasy.observability.trace import STATES, load_trace
from shopeasy.shop.seed_data import LAST_NAMES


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
def call_monitoring(limit: Annotated[int, Query(ge=1, le=500)] = 100) -> dict:
    return monitoring.snapshot(settings.log_dir, limit, _labels())


@router.get("/review-queue")
def daily_review_queue() -> dict:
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
    return {"at": notice["at"] if notice else None, "items": items}


@router.get("/security-events")
async def security_events(limit: Annotated[int, Query(ge=1, le=500)] = 100) -> dict:
    """The latest guardrail triggers (log every trigger, review regularly), newest first.
    Already PII-masked when written; kept 30 days."""
    path = settings.log_dir / "security.jsonl"
    lines = path.read_text().splitlines() if path.exists() else []
    return {"events": [json.loads(line) for line in reversed(lines[-limit:])]}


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


BRAIN_RUN = re.compile(r"^\d{8}-\d{6}$")
LIVE_RUN = re.compile(r"^live-\d{8}-\d{6}-")


@router.get("/evals")
async def eval_scores(limit: Annotated[int, Query(ge=1, le=50)] = 10) -> dict:
    """The latest eval runs (brain L1 and Sara L2), newest first: overall score, hard fails, latency, cost."""
    runs = sorted(settings.reports_dir.iterdir(), reverse=True) if settings.reports_dir.is_dir() else []
    out: dict[str, list] = {"brain": [], "live": []}
    for run in runs:
        kind = "brain" if BRAIN_RUN.match(run.name) else "live" if LIVE_RUN.match(run.name) else None
        if kind is None or len(out[kind]) >= limit or not (run / "summary.json").is_file():
            continue
        data = json.loads((run / "summary.json").read_text())
        total = data.get("summary", {}).get("all")
        if not total:
            continue
        meta = {k: data.get(k) for k in ("model", "splits", "git", "cost")}
        out[kind].append({"run": run.name, **meta, **total})
    return out


# --- call review ------------------------------------------------------------

CallId = Annotated[str, Path(pattern=r"^[0-9A-Za-z_-]{1,64}$")]
RUBRICS = REPO_ROOT / "evals" / "rubrics"


def failure_modes() -> list[str]:
    """The failure tags: one per rubric file. Session success is the verdict itself, not a tag."""
    return sorted(p.stem for p in RUBRICS.glob("*.md") if p.stem not in ("README", "session_success"))


class Label(BaseModel):
    """One review of a call. Fail needs a note; the turn and the state where it broke are optional. `modes` are
    the failure tags (a mode with at least one instance in the call), on a Pass too: style modes do not fail the
    session (evals/rubrics/session_success.md)."""

    verdict: Literal["pass", "fail", "defer"]
    note: str = Field("", max_length=2000)
    broke_turn: int | None = Field(None, ge=0)
    broke_state: Literal[STATES] | None = None  # type: ignore[valid-type]
    modes: list[str] = Field(default_factory=list, max_length=32)
    guardrails: dict[
        Literal["output_gate", "pii", "transcript_monitor"], Literal["valid", "false_positive"]
    ] = Field(default_factory=dict)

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
    runner: str = "",
    caller_type: str = "",
    version: str = "",
    failure_tag: str = "",
    length: Literal["", "short", "medium", "long"] = "",
    disagreement: bool = False,
    queue: bool = False,
) -> dict:
    """Real calls, newest first, with their latest label: the review queue (all real calls while they are
    few, §9). shortcut: every trace is parsed per request; index them when calls reach the thousands."""
    paths = sorted(
        (settings.log_dir / "calls").glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    labels, out = _labels(), []
    daily = {row["call_id"]: row["sample"] for row in daily_review_queue()["items"]} if queue else {}
    for path in paths:
        if queue and path.stem not in daily:
            continue
        try:
            t = load_trace(path)
        except (FileNotFoundError, json.JSONDecodeError):
            continue
        label = (labels.get(t["call_id"]) or [None])[-1]
        scores = t["monitoring"]
        result = scores.get("session_success")
        mismatch = bool(label and label["verdict"] in ("pass", "fail") and result
                        and (label["verdict"] == "fail") != result["fail"])  # fmt: skip
        seconds = t["duration_s"]
        bucket = "short" if seconds < 60 else "medium" if seconds < 180 else "long"
        versions = t["versions"] or {}
        tags = set((label or {}).get("modes") or []) | {m for m, score in scores.items() if score["fail"]}
        call_language = (t["ended"] or {}).get("language")
        if (
            (language and call_language != language)
            or (runner and t["runner"] != runner)
            or (caller_type and t["caller_type"] != caller_type)
            or (length and bucket != length)
            or (
                version
                and not any(str(v).lower().startswith(version.lower()) for v in versions.values() if v)
            )
            or (failure_tag and failure_tag not in tags)
            or (disagreement and not mismatch)
        ):
            continue
        out.append({
            "call_id": t["call_id"], "started_at": t["started_at"], "duration_s": t["duration_s"],
            "runner": t["runner"], "caller_type": t["caller_type"], "customer": t["customer"],
            "language": (t["ended"] or {}).get("language"), "outcome": (t["ended"] or {}).get("outcome"),
            "turns": sum(1 for x in t["turns"] if x["role"] == "customer"), "flags": len(t["flags"]),
            "verdict": t["verdict"], "audio": bool(t["audio"]), "cost_usd": t["totals"]["cost_usd"],
            "label": label, "judge_disagrees": mismatch,
            "sample": daily.get(t["call_id"]), "versions": versions,
        })  # fmt: skip
        if len(out) >= limit and not queue:
            break
    if queue:
        rank = {cid: index for index, cid in enumerate(daily)}
        out.sort(key=lambda call: rank[call["call_id"]])
    return {"calls": out[:limit], "left": sum(1 for c in out if c["label"] is None), "modes": failure_modes()}


@router.get("/calls/{call_id}")
async def call_trace(call_id: CallId) -> dict:
    trace = load_trace(_trace_path(call_id))
    return {"trace": trace, "guardrail_trips": sorted(monitoring.guardrail_trips(trace)), "labels": _labels().get(call_id, []),
            "actions": review_queue.actions(settings.log_dir, call_id)}  # fmt: skip


class ReviewAction(BaseModel):
    action: Literal["golden", "judge", "eval_bug"]
    note: str = Field("", max_length=2000)


@router.post("/calls/{call_id}/actions")
def review_action(call_id: CallId, request: ReviewAction) -> dict:
    _trace_path(call_id)
    label = (_labels().get(call_id) or [None])[-1]
    if request.action in ("golden", "judge") and (not label or label["verdict"] == "defer"):
        raise HTTPException(409, "Review this call as Pass or Fail first")
    note = request.note.strip()
    if request.action == "eval_bug" and not note:
        raise HTTPException(422, "Describe what the evaluator got wrong")
    if note:
        note = OutputGate.from_limits(settings.limits, known_names=LAST_NAMES).mask(note)[0]
    return {"action": review_queue.add_action(settings.log_dir, call_id, request.action, label, note)}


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
    if not entry["guardrails"]:
        entry.pop("guardrails")
    settings.reviews_path.parent.mkdir(parents=True, exist_ok=True)
    with open(settings.reviews_path, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {"label": entry, "labels": _labels().get(call_id, [])}


# --- Darija agreement (decision 0013): pass 1 corrects Claude's draft, pass 2 is blind ----------------


class DarijaLabel(BaseModel):
    """Fail = true for each criterion (evals/rubrics/), null = does not apply; `rewrite` is your better Darija."""

    wrong_language: bool | None
    darija_unnatural: bool | None
    reason: str = Field("", max_length=1000)
    rewrite: str = Field("", max_length=2000)


@router.get("/agreement/{round_}/{pass_}")
async def agreement_pass(
    round_: Annotated[int, Path(ge=1, le=99)], pass_: Annotated[int, Path(ge=1, le=2)]
) -> dict:
    try:
        agreement.check_open(round_, pass_, datetime.now(UTC))
        items = agreement.items_of(round_)
    except FileNotFoundError as e:
        raise HTTPException(404, f"no round {round_}") from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    random.Random(pass_).shuffle(items)  # the same order as the terminal tool, a different one per pass
    return {"items": items, "labels": agreement.labels_of(round_, pass_), "criteria": list(agreement.CRITERIA),
            "drafts": agreement.drafts(round_) if pass_ == 1 else {}}  # fmt: skip


@router.post("/agreement/{round_}/{pass_}/{item_id}")
async def agreement_label(round_: Annotated[int, Path(ge=1, le=99)], pass_: Annotated[int, Path(ge=1, le=2)],
                          item_id: Annotated[str, Path(pattern=r"^i\d{2,3}$")], label: DarijaLabel) -> dict:  # fmt: skip
    try:
        entry = agreement.save(round_, pass_, {"id": item_id, **label.model_dump()}, datetime.now(UTC))
    except FileNotFoundError as e:
        raise HTTPException(404, f"no round {round_}") from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return {"label": entry, "done": len(agreement.labels_of(round_, pass_))}
