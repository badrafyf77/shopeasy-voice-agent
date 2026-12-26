"""FastAPI backend: health check, the Gemini Live WebSocket, the demo and manager APIs; loads the brain once."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any

import uvicorn
from fastapi import FastAPI, HTTPException, Path, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from google.adk.agents import LiveRequestQueue
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, ValidationError

from shopeasy.api import demo, manager
from shopeasy.api.messages import AudioMessage, ControlMessage, TextMessage, browser_message
from shopeasy.brain.brain import build_brain
from shopeasy.brain.lm import configure_serving_cache, make_lm
from shopeasy.brain.summary import TicketSummarizer
from shopeasy.config import settings
from shopeasy.core.gate import OutputGate
from shopeasy.core.gateway import ShopGateway
from shopeasy.core.limits import CallTimer, Limits
from shopeasy.core.live_tools import CallTools
from shopeasy.core.monitor import TranscriptMonitor
from shopeasy.core.refunds import open_refund_workflow
from shopeasy.core.state import CallState, CallStore
from shopeasy.evals import review_queue, versions
from shopeasy.evals.monitoring import JUDGES, Worker
from shopeasy.live.agent import create_live_agent, live_run_config, sara_version
from shopeasy.live.call import LiveCall
from shopeasy.live.recording import CallRecorder
from shopeasy.mcp_servers.common import token_service
from shopeasy.observability.events import EventBus, Observer, purge_expired
from shopeasy.observability.trace import brain_version, call_ended, call_started, version_id
from shopeasy.observability.trace import versions as version_parts
from shopeasy.shop.seed_data import LAST_NAMES

logger = logging.getLogger(__name__)
APP_NAME = "shopeasy"
DEFAULT_USER_ID = "browser-user"
POLICY_VIOLATION = 1008
TRY_AGAIN_LATER = 1013


class Runtime:
    """Shared by every call; each WebSocket builds its own call state, tools, Sara agent and runner."""

    session_service: InMemorySessionService
    store: CallStore
    gate: OutputGate
    observer: Observer
    limits: Limits
    monitoring: Worker | None = None


runtime: Runtime | None = None


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global runtime
    # The brain: loaded once.
    configure_serving_cache()
    gateway = ShopGateway(settings.mcp_readonly_url, settings.mcp_readwrite_url, token_service(settings))
    app.state.gateway = gateway
    app.state.brain = build_brain(settings, serving=True)  # refuses LMs without native tool calls
    app.state.summarizer = TicketSummarizer()
    app.state.summarizer.set_lm(
        make_lm(
            settings.brain_model,
            settings.openai_api_key,
            serving=True,
            reasoning_effort=settings.brain_reasoning_effort,
        )
    )
    rt = Runtime()
    rt.session_service = InMemorySessionService()
    rt.store = CallStore(gateway.record_call)
    # shortcut: the fake shop's last names from the seed; a real shop would load customer names from its DB.
    # First names are left out: Sara reads one back on purpose during the identity check.
    rt.gate = OutputGate.from_limits(settings.limits, known_names=LAST_NAMES)
    rt.observer = Observer(
        EventBus(), settings.log_dir, mask=lambda s: rt.gate.mask(s)[0], log_mask=rt.gate.mask_saved
    )
    rt.limits = Limits.from_config(settings.limits)
    rt.monitoring = Worker(settings.log_dir, rt.observer, judges=JUDGES if settings.monitoring_judges else ())
    parts = version_parts(
        rt.limits, sara=sara_version(None), brain=brain_version(app.state.brain), models=_models()
    )
    versions.register(settings.log_dir, version_id(parts))
    logger.info("Agent backend initialized with live model %s", settings.live_model)
    retention = asyncio.create_task(
        _purge_daily(settings.log_dir, settings.limits["privacy"]["retention_days"])
    )
    scoring = asyncio.create_task(rt.monitoring.run())
    reviews = asyncio.create_task(review_queue.run_daily(settings.log_dir, settings.reviews_path))
    try:
        async with open_refund_workflow(gateway, settings.workflow_db_path) as refunds:
            app.state.refunds = refunds
            runtime = rt
            app.state.observer = rt.observer  # the caller's verdict is written to the call's trace
            yield
    finally:
        runtime = None
        for task in (scoring, retention, reviews):
            task.cancel()
        await asyncio.gather(scoring, retention, reviews, return_exceptions=True)


def _labelled_calls() -> frozenset[str]:
    """Calls with a review label are kept past the retention days: the evals need them."""
    path = settings.reviews_path
    if not path.exists():
        return frozenset()
    return frozenset(json.loads(line)["call_id"] for line in path.read_text().splitlines() if line.strip())


async def _purge_daily(log_dir, days: int) -> None:
    while True:
        try:
            keep = await asyncio.to_thread(_labelled_calls)
            if n := await asyncio.to_thread(
                purge_expired, log_dir, days, audio_dir=settings.call_audio_dir, keep=keep
            ):
                logger.info("Retention: deleted %d call logs older than %d days", n, days)
        except Exception:  # never take the backend down over housekeeping
            logger.exception("Retention purge failed")
        await asyncio.sleep(24 * 3600)


app = FastAPI(title="ShopEasy backend", lifespan=lifespan)
# The Next.js pages call the backend from the browser (another origin); the WebSocket checks Origin itself.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_methods=["GET", "POST", "PUT"],  # POST: refund decisions, review labels, the caller's verdict
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(demo.router)
app.include_router(manager.router)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "ok": True,
        "live_model": settings.live_model,
        "fallback_live_model": settings.fallback_live_model,
    }


@app.websocket("/live")
async def live(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if not _origin_allowed(origin):
        logger.warning("Rejected live WebSocket from disallowed origin: %s", origin)
        await websocket.close(code=POLICY_VIOLATION)
        return

    await websocket.accept()
    rt = _runtime()
    if len(rt.store.active()) >= rt.limits.max_active_calls:
        logger.warning("Refused a call: %d are active", len(rt.store.active()))
        await websocket.send_json({"type": "call_ended", "reason": "busy"})
        await websocket.close(code=TRY_AGAIN_LATER)
        return
    call_id = str(uuid.uuid4())
    try:
        await _run_call(websocket, rt, await rt.store.start(call_id))
    finally:
        rt.store.drop(call_id)


async def _run_call(websocket: WebSocket, rt: Runtime, state: CallState) -> None:
    user_id = websocket.query_params.get("user_id", DEFAULT_USER_ID)
    tools = CallTools(
        state,
        rt.store,
        websocket.app.state.gateway,
        rt.limits,
        rt.observer,
        brain=websocket.app.state.brain,
        live_dialogue=True,
        gate=rt.gate,
        refunds=websocket.app.state.refunds,
        summarizer=websocket.app.state.summarizer,
    )
    runner = Runner(
        app_name=APP_NAME,
        agent=create_live_agent(tools, settings.live_model),
        session_service=rt.session_service,
    )
    fallback = (  # used only if the main model fails before the call starts
        Runner(app_name=APP_NAME, agent=create_live_agent(tools, settings.fallback_live_model),
               session_service=rt.session_service)
        if settings.fallback_live_model and settings.fallback_live_model != settings.live_model
        else None
    )  # fmt: skip
    await rt.session_service.create_session(app_name=APP_NAME, user_id=user_id, session_id=state.call_id)
    recorder = (
        CallRecorder(settings.call_audio_dir / f"{state.call_id}.wav") if settings.record_calls else None
    )
    call_started(
        tools,
        runner="real",
        caller_type="person",
        sara=sara_version(tools),
        brain=brain_version(websocket.app.state.brain),
        models=_models(),
        recorded=recorder is not None,
    )
    await websocket.send_json({"type": "call_started", "call_id": state.call_id})  # for the caller's verdict
    call = LiveCall(
        tools,
        runner,
        live_run_config(),
        user_id,
        websocket.send_json,
        TranscriptMonitor(rt.gate),
        CallTimer(rt.limits),
        correct_hard_flags=settings.monitor_correction,
        fallback_runner=fallback,
        recorder=recorder,
        recorded_greeting=True,
    )
    live_request_queue = LiveRequestQueue()

    async def upstream() -> None:
        while True:
            payload = await websocket.receive_json()
            if isinstance(payload, dict) and payload.get("type") == "text":
                await call.interrupt_greeting()
            if _forward_browser_payload(
                payload,
                live_request_queue,
                on_text=call.customer_typed,
                on_audio=call.caller_audio,
            ):
                return

    tasks = [asyncio.create_task(upstream()), asyncio.create_task(call.run(live_request_queue))]
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except WebSocketDisconnect:
        logger.info("Browser live session disconnected: %s", state.call_id)
    finally:
        live_request_queue.close()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        try:
            await rt.store.end(state.call_id, "hung_up")
        except Exception:  # the shop's row is not updated; the note, the audio and the log below still are
            logger.exception("Call record not saved for %s", state.call_id)
        await tools.callbacks.finish()  # the staff note for a handoff ticket, once the caller is gone
        try:
            if recorder and (audio := await asyncio.to_thread(recorder.save)):
                tools._emit("audio_saved", audio)
        except Exception:
            logger.exception("Call audio not saved for %s", state.call_id)
        call_ended(tools)
        if rt.monitoring is not None:
            rt.monitoring.wake.set()
        await rt.session_service.delete_session(app_name=APP_NAME, user_id=user_id, session_id=state.call_id)
        with contextlib.suppress(Exception):
            await websocket.close()


class Verdict(BaseModel):
    solved: bool


CallId = Annotated[str, Path(pattern=r"^[0-9a-f-]{36}$")]


@app.post("/api/calls/{call_id}/verdict")
async def caller_verdict(call_id: CallId, verdict: Verdict, request: Request) -> dict:
    """The caller's "was your problem solved?" after hanging up (a button on the call page).
    Once per call; the call must exist."""
    log = settings.log_dir / "calls" / f"{call_id}.jsonl"
    if not log.is_file():
        raise HTTPException(404, "no such call")
    if '"kind":"caller_verdict"' in log.read_text():
        raise HTTPException(409, "already answered")
    request.app.state.observer.emit(call_id, "caller_verdict", {"solved": verdict.solved})
    return {"ok": True}


def _models() -> dict:
    """The model ids asked for (the ids served are logged per call: live_served, brain_turn.lm)."""
    return {"live_model": settings.live_model, "fallback_live_model": settings.fallback_live_model,
            "brain_model": settings.brain_model, "brain_fallback_model": settings.brain_fallback_model,
            "brain_reasoning_effort": settings.brain_reasoning_effort}  # fmt: skip


def _runtime() -> Runtime:
    if runtime is None:
        raise RuntimeError("Backend runtime has not initialized.")
    return runtime


def _origin_allowed(origin: str | None) -> bool:
    if not origin:
        return True
    allowed = {value.rstrip("/") for value in settings.allowed_origins}
    return "*" in allowed or origin.rstrip("/") in allowed


def _forward_browser_payload(
    payload: Any, live_request_queue: LiveRequestQueue, on_text=None, on_audio=None
) -> bool:
    """Validate one browser message and forward it to ADK. Invalid messages are dropped. The starter UI's
    activity_start/end signals are dropped too: Live runs automatic VAD (manual signals would clash).

    Returns True when the browser requested the session to close.
    """
    try:
        msg = browser_message.validate_python(payload)
    except ValidationError as e:
        logger.warning("Dropped invalid browser message: %s", e.errors(include_input=False)[:3])
        return False
    match msg:
        case TextMessage():
            if on_text:  # typed text counts as the customer's answer (decision 0004)
                on_text(msg.text)
            live_request_queue.send_content(types.Content(role="user", parts=[types.Part(text=msg.text)]))
        case AudioMessage():  # also ImageMessage (subclass)
            data = msg.bytes
            if on_audio and msg.type == "audio":  # the call's recording
                on_audio(data)
            live_request_queue.send_realtime(types.Blob(data=data, mime_type=msg.mime_type))
        case ControlMessage(type="close"):
            return True
    return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if not os.getenv("GOOGLE_API_KEY"):
        logger.warning("GOOGLE_API_KEY is not set; model calls will fail until it is configured.")
    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
