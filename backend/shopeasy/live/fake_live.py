"""A free, scripted stand-in for a Gemini Live model: ADK's real `run_live` flow runs (tool dispatch,
streaming tools, events), and a Python function answers each content the flow sends to the model.

Used by the spikes, the backend wiring tests and the L2 harness self-tests (never a real model in CI).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from google.adk.models.base_llm import BaseLlm
from google.adk.models.base_llm_connection import BaseLlmConnection
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

# What the fake model receives (one content and whether ADK sent it as a partial update)
# → what it answers (zero or more responses).
Respond = Callable[["Sent"], list[LlmResponse]]
Hear = Callable[[types.Blob], list[LlmResponse]]  # the caller's audio chunks (L3 harness tests)


@dataclass
class Sent:
    content: types.Content
    partial: bool

    @property
    def text(self) -> str:
        return "".join(p.text or "" for p in self.content.parts or [])

    @property
    def function_responses(self) -> list[types.FunctionResponse]:
        return [p.function_response for p in self.content.parts or [] if p.function_response]


def say(text: str) -> list[LlmResponse]:
    """The model speaks one turn, transcribed as Gemini's ADK connection reports it: a partial chunk,
    then the finished text."""
    return [
        LlmResponse(output_transcription=types.Transcription(text=text, finished=False), partial=True),
        LlmResponse(output_transcription=types.Transcription(text=text, finished=True), partial=False),
        LlmResponse(turn_complete=True),
    ]


def call(name: str, call_id: str = "", **args) -> list[LlmResponse]:
    part = types.Part(function_call=types.FunctionCall(id=call_id or None, name=name, args=args))
    return [LlmResponse(content=types.Content(role="model", parts=[part])), LlmResponse(turn_complete=True)]


@dataclass
class _Connection(BaseLlmConnection):
    respond: Respond
    sent: list[Sent]
    hear: Hear | None = None
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)

    async def send_history(self, history: list[types.Content]) -> None:
        pass

    async def send_content(self, content: types.Content) -> None:
        await self._send_content(content)

    async def _send_content(self, content: types.Content, *, partial: bool = False) -> None:
        sent = Sent(content, partial)
        self.sent.append(sent)
        for response in self.respond(sent):
            self.queue.put_nowait(response)

    async def send_realtime(self, blob) -> None:
        for response in self.hear(blob) if self.hear else []:
            self.queue.put_nowait(response)

    async def send_context_update(self, *, system_instruction=None, tools=None) -> None:
        pass

    async def receive(self) -> AsyncGenerator[LlmResponse, None]:
        while (response := await self.queue.get()) is not None:
            yield response

    async def close(self) -> None:
        self.queue.put_nowait(None)


class FakeLive(BaseLlm):
    """`Agent(model=FakeLive(respond=...))`. `sent` records everything ADK sent to the model;
    `requests` the LlmRequest of each connection (instruction, tool declarations, live config)."""

    model: str = "fake-live"
    respond: Respond
    hear: Hear | None = None
    sent: list[Sent] = []
    requests: list[LlmRequest] = []

    async def generate_content_async(self, llm_request, stream=False):
        raise NotImplementedError("FakeLive is live-only")
        yield  # pragma: no cover

    @asynccontextmanager
    async def connect(self, llm_request: LlmRequest):
        self.requests.append(llm_request)
        yield _Connection(self.respond, self.sent, self.hear)
