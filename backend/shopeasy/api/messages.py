"""Browser → backend WebSocket messages, validated at the boundary (book G8).

Anything that does not match is dropped before it can reach Gemini Live.
"""

from __future__ import annotations

import base64
import binascii
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator

MAX_AUDIO_B64 = 64_000  # ~48 KB of PCM per chunk (the UI sends ~100 ms chunks)
MAX_IMAGE_B64 = 2_000_000
MAX_TEXT = 2_000


class _Msg(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _decode(data: str) -> bytes:
    if data.startswith("data:") and "," in data:
        data = data.split(",", 1)[1]
    try:
        return base64.b64decode(data, validate=True)
    except binascii.Error as e:
        raise ValueError("data is not valid base64") from e


class TextMessage(_Msg):
    type: Literal["text"]
    text: str = Field(min_length=1, max_length=MAX_TEXT)


class AudioMessage(_Msg):
    type: Literal["audio"]
    data: str = Field(max_length=MAX_AUDIO_B64)
    mime_type: Literal["audio/pcm;rate=16000", "audio/pcm"] = "audio/pcm;rate=16000"

    @field_validator("data")
    @classmethod
    def _base64(cls, v: str) -> str:
        _decode(v)
        return v

    @property
    def bytes(self) -> bytes:
        return _decode(self.data)


class ImageMessage(AudioMessage):
    type: Literal["image"]  # type: ignore[assignment]
    data: str = Field(max_length=MAX_IMAGE_B64)
    mime_type: Literal["image/jpeg", "image/png"] = "image/jpeg"  # type: ignore[assignment]


class ControlMessage(_Msg):
    type: Literal["activity_start", "activity_end", "close"]


BrowserMessage = Annotated[
    TextMessage | AudioMessage | ImageMessage | ControlMessage, Field(discriminator="type")
]
browser_message = TypeAdapter(BrowserMessage)
