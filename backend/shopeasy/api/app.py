"""FastAPI backend: health check, the Gemini Live WebSocket, the manager API; loads the brain once."""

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
from google.adk.agents import LiveRequestQueue
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types
from pydantic import ValidationError

from shopeasy.api import manager
from shopeasy.api.messages import AudioMessage, ControlMessage, TextMessage, browser_message
from shopeasy.brain.brain import build_brain
from shopeasy.brain.lm import configure_serving_cache
from shopeasy.config import settings
from shopeasy.core.gateway import ShopGateway
from shopeasy.core.refunds import open_refund_workflow
from shopeasy.live.agent import create_live_agent
from shopeasy.live.events import event_to_browser_messages
from shopeasy.mcp_servers.common import token_service
from shopeasy.observability.events import enable_tracing

logger = logging.getLogger(__name__)
APP_NAME = "shopeasy"
DEFAULT_USER_ID = "browser-user"
POLICY_VIOLATION = 1008


class Runtime:
    session_service: InMemorySessionService
    runner: Runner


runtime: Runtime | None = None


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global runtime
    session_service = InMemorySessionService()
    agent = create_live_agent(model=settings.live_model)
    runtime = Runtime()
    runtime.session_service = session_service
    runtime.runner = Runner(
        app_name=APP_NAME,
        agent=agent,
        session_service=session_service,
    )
    logger.info("Agent backend initialized with live model %s", settings.live_model)

    # The brain (book H3): loaded once. Tracing first: autolog must be on before any dspy.context.
    try:
        enable_tracing(settings.mlflow_tracking_uri)
    except Exception as e:  # no MLflow (local dev without compose): run untraced
        logger.warning("MLflow tracing is off: %s", e)
    configure_serving_cache()
    gateway = ShopGateway(settings.mcp_readonly_url, settings.mcp_readwrite_url, token_service(settings))
    app.state.gateway = gateway
    app.state.brain = build_brain(settings, serving=True)  # refuses LMs without native tool calls
    async with open_refund_workflow(gateway, settings.workflow_db_path) as refunds:
        app.state.refunds = refunds
        yield
    runtime = None


app = FastAPI(title="ShopEasy backend", lifespan=lifespan)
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
    user_id = websocket.query_params.get("user_id", DEFAULT_USER_ID)
    session_id = websocket.query_params.get("session_id", str(uuid.uuid4()))
    await _get_or_create_session(user_id, session_id)

    live_request_queue = LiveRequestQueue()

    async def upstream() -> None:
        while True:
            payload = await websocket.receive_json()
            if _forward_browser_payload(payload, live_request_queue):
                return

    async def downstream() -> None:
        run_config = RunConfig(
            streaming_mode=StreamingMode.BIDI,
            response_modalities=["AUDIO"],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            speech_config=types.SpeechConfig(
                language_code="en-US",
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
                ),
            ),
        )
        try:
            async with contextlib.aclosing(
                _runtime().runner.run_live(
                    user_id=user_id,
                    session_id=session_id,
                    live_request_queue=live_request_queue,
                    run_config=run_config,
                )
            ) as events:
                async for event in events:
                    for message in event_to_browser_messages(event):
                        await websocket.send_json(message)
        except Exception as exc:  # noqa: BLE001 - surface model/session failures to browser.
            logger.exception("Live session failed for %s", session_id)
            with contextlib.suppress(Exception):
                await websocket.send_json(
                    {
                        "type": "error",
                        "message": f"Live session failed: {type(exc).__name__}: {exc}",
                    }
                )
            return

    tasks = [asyncio.create_task(upstream()), asyncio.create_task(downstream())]
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
        for task in pending:
            task.cancel()
    except WebSocketDisconnect:
        logger.info("Browser live session disconnected: %s", session_id)
    finally:
        live_request_queue.close()
        for task in tasks:
            if not task.done():
                task.cancel()


def _runtime() -> Runtime:
    if runtime is None:
        raise RuntimeError("Backend runtime has not initialized.")
    return runtime


def _origin_allowed(origin: str | None) -> bool:
    if not origin:
        return True
    allowed = {value.rstrip("/") for value in settings.allowed_origins}
    return "*" in allowed or origin.rstrip("/") in allowed


def _forward_browser_payload(payload: Any, live_request_queue: LiveRequestQueue) -> bool:
    """Validate one browser message and forward it to ADK. Invalid messages are dropped.

    Returns True when the browser requested the session to close.
    """
    try:
        msg = browser_message.validate_python(payload)
    except ValidationError as e:
        logger.warning("Dropped invalid browser message: %s", e.errors(include_input=False)[:3])
        return False
    match msg:
        case TextMessage():
            live_request_queue.send_content(types.Content(role="user", parts=[types.Part(text=msg.text)]))
        case AudioMessage():  # also ImageMessage (subclass)
            live_request_queue.send_realtime(types.Blob(data=msg.bytes, mime_type=msg.mime_type))
        case ControlMessage(type="activity_start"):
            live_request_queue.send_activity_start()
        case ControlMessage(type="activity_end"):
            live_request_queue.send_activity_end()
        case ControlMessage(type="close"):
            return True
    return False


async def _get_or_create_session(user_id: str, session_id: str) -> None:
    rt = _runtime()
    session = await rt.session_service.get_session(
        app_name=APP_NAME,
        user_id=user_id,
        session_id=session_id,
    )
    if session is None:
        await rt.session_service.create_session(
            app_name=APP_NAME,
            user_id=user_id,
            session_id=session_id,
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if not os.getenv("GOOGLE_API_KEY"):
        logger.warning("GOOGLE_API_KEY is not set; model calls will fail until it is configured.")
    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
