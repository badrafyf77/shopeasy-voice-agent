"""Spike C (Phase 5, free): what ADK 2.16 `run_live` sends to the model for a streaming tool (decision 0004).

A scripted fake Live model (`shopeasy.live.fake_live`) stands in for Gemini, so ADK's real live flow runs.
"""

import asyncio

from google.adk.agents import Agent, LiveRequestQueue
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types
from shopeasy.live.fake_live import FakeLive, call, say

PENDING = "The function is running asynchronously and the results are pending."


async def ask_brain(request_en: str):
    """Ask the brain."""
    await asyncio.sleep(0.05)
    yield {"status": "still_working"}
    await asyncio.sleep(0.05)
    yield {"status": "answered", "say": "Your order ships tomorrow."}


def respond(sent):
    if sent.text == "where is my order":
        return call("ask_brain", request_en="order status")
    if any(fr.response.get("status") == "answered" for fr in sent.function_responses):
        return say("It ships tomorrow.")
    return []


async def test_streaming_tool_sends_pending_then_each_yield_with_the_same_call_id():
    model = FakeLive(respond=respond)
    agent = Agent(name="sara", model=model, instruction="x", tools=[ask_brain])
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="a", user_id="u", session_id="s")
    runner = Runner(app_name="a", agent=agent, session_service=sessions)
    queue = LiveRequestQueue()
    queue.send_content(types.Content(role="user", parts=[types.Part(text="where is my order")]))
    events = []

    async def consume():
        run_config = RunConfig(streaming_mode=StreamingMode.BIDI, response_modalities=["AUDIO"])
        async for e in runner.run_live(
            user_id="u", session_id="s", live_request_queue=queue, run_config=run_config
        ):
            events.append(e)
            if e.output_transcription and e.output_transcription.text == "It ships tomorrow.":
                return

    await asyncio.wait_for(consume(), 5)
    queue.close()

    responses = [(s.partial, fr.id, fr.response) for s in model.sent for fr in s.function_responses]
    call_id = responses[0][1]
    # 1. "pending" at once, as a full (turn-completing) response: the model speaks its filler now.
    # 2. every yield follows as a *partial* response with the same call id.
    assert responses == [
        (False, call_id, {"status": PENDING}),
        (True, call_id, {"status": "still_working"}),
        (True, call_id, {"status": "answered", "say": "Your order ships tomorrow."}),
    ]
    # 3. only the "pending" response shows up as a run_live event: the code layer's observer is what
    #    records the real ask_brain results (UI, harness).
    parts = [p for e in events for p in (e.content and e.content.parts) or []]
    assert [p.function_response.response for p in parts if p.function_response] == [{"status": PENDING}]
    # 4. the tool declaration reaches the model with the docstring as its description.
    [decl] = [d for t in model.requests[0].config.tools for d in t.function_declarations]
    assert (decl.name, decl.description) == ("ask_brain", "Ask the brain.")
