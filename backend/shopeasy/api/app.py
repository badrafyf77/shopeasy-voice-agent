"""FastAPI backend: health check, the Gemini Live WebSocket, the demo and manager APIs; loads the brain once."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import uuid
from collections.abc import AsyncIterator
from typing import Any

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from google.adk.agents import LiveRequestQueue
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types
from pydantic import ValidationError

from shopeasy.api import demo, dev, manager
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
from shopeasy.core.state import CallStore
from shopeasy.live.agent import create_live_agent, live_run_config
from shopeasy.live.call import LiveCall
from shopeasy.mcp_servers.common import token_service
from shopeasy.observability.events import EventBus, Observer, enable_tracing, purge_expired
from shopeasy.shop.seed_data import LAST_NAMES

logger = logging.getLogger(__name__)
APP_NAME = "shopeasy"
DEFAULT_USER_ID = "browser-user"
POLICY_VIOLATION = 1008


class Runtime:
    """Shared by every call; each WebSocket builds its own call state, tools, Sara agent and runner."""

    session_service: InMemorySessionService
    store: CallStore
    gate: OutputGate
    observer: Observer
    limits: Limits


runtime: Runtime | None = None


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global runtime
    # The brain (book H3): loaded once. Tracing first: autolog must be on before any dspy.context.
    try:
        enable_tracing(settings.mlflow_tracking_uri)
    except Exception as e:  # no MLflow (local dev without compose): run untraced
        logger.warning("MLflow tracing is off: %s", e)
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
    rt.observer = Observer(EventBus(), settings.log_dir, mask=lambda s: rt.gate.mask(s)[0])
    rt.limits = Limits.from_config(settings.limits)
    logger.info("Agent backend initialized with live model %s", settings.live_model)
    retention = asyncio.create_task(
        _purge_daily(settings.log_dir, settings.limits["privacy"]["retention_days"])
    )
    async with open_refund_workflow(gateway, settings.workflow_db_path) as refunds:
        app.state.refunds = refunds
        runtime = rt
        yield
    runtime = None
    retention.cancel()


async def _purge_daily(log_dir, days: int) -> None:
    while True:
        try:
            if n := await asyncio.to_thread(purge_expired, log_dir, days):
                logger.info("Retention: deleted %d call logs older than %d days", n, days)
        except Exception:  # never take the backend down over housekeeping
            logger.exception("Retention purge failed")
        await asyncio.sleep(24 * 3600)


app = FastAPI(title="ShopEasy backend", lifespan=lifespan)
# The Next.js pages call the backend from the browser (another origin); the WebSocket checks Origin itself.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(demo.router)
app.include_router(manager.router)
app.include_router(dev.router)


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
    user_id = websocket.query_params.get("user_id", DEFAULT_USER_ID)
    state = await rt.store.start(str(uuid.uuid4()))
    tools = CallTools(
        state,
        rt.store,
        websocket.app.state.gateway,
        rt.limits,
        rt.observer,
        brain=websocket.app.state.brain,
        gate=rt.gate,
        refunds=websocket.app.state.refunds,
        summarizer=websocket.app.state.summarizer,
    )
    runner = Runner(
        app_name=APP_NAME,
        agent=create_live_agent(tools, settings.live_model),
        session_service=rt.session_service,
    )
    fallback = (  # used only if the main model fails before the call starts (plan 10.1)
        Runner(app_name=APP_NAME, agent=create_live_agent(tools, settings.fallback_live_model),
               session_service=rt.session_service)
        if settings.fallback_live_model and settings.fallback_live_model != settings.live_model
        else None
    )  # fmt: skip
    await rt.session_service.create_session(app_name=APP_NAME, user_id=user_id, session_id=state.call_id)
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
    )
    live_request_queue = LiveRequestQueue()

    async def upstream() -> None:
        while True:
            payload = await websocket.receive_json()
            if _forward_browser_payload(payload, live_request_queue, on_text=call.customer_typed):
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
        await rt.store.end(state.call_id, "hung_up")
        await tools.finish()  # the staff note for a handoff ticket, once the caller is gone
        await rt.session_service.delete_session(app_name=APP_NAME, user_id=user_id, session_id=state.call_id)
        with contextlib.suppress(Exception):
            await websocket.close()


def _runtime() -> Runtime:
    if runtime is None:
        raise RuntimeError("Backend runtime has not initialized.")
    return runtime


def _origin_allowed(origin: str | None) -> bool:
    if not origin:
        return True
    allowed = {value.rstrip("/") for value in settings.allowed_origins}
    return "*" in allowed or origin.rstrip("/") in allowed


def _forward_browser_payload(payload: Any, live_request_queue: LiveRequestQueue, on_text=None) -> bool:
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
            live_request_queue.send_realtime(types.Blob(data=msg.bytes, mime_type=msg.mime_type))
        case ControlMessage(type="close"):
            return True
    return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if not os.getenv("GOOGLE_API_KEY"):
        logger.warning("GOOGLE_API_KEY is not set; model calls will fail until it is configured.")
    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
