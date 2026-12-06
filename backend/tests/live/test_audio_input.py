"""The caller's audio must reach Live with the current `audio=` field, whatever the model's name."""

import pytest
import shopeasy.live.agent  # noqa: F401  (applies the fix)
from google.adk.models.gemini_llm_connection import GeminiLlmConnection
from google.genai import types


class FakeSession:
    def __init__(self):
        self.sent = []

    async def send_realtime_input(self, **kwargs):
        self.sent.append(kwargs)


@pytest.mark.parametrize(
    "model", ["gemini-4-live", "gemini-3.8-live", "gemini-2.5-flash-native-audio-preview-12-2025"]
)
async def test_audio_goes_as_audio_for_every_live_model(model):
    session = FakeSession()
    blob = types.Blob(data=b"\0\0", mime_type="audio/pcm;rate=16000")
    await GeminiLlmConnection(session, model_version=model).send_realtime(blob)
    assert session.sent == [{"audio": blob}]


async def test_other_realtime_input_is_unchanged():
    session = FakeSession()
    await GeminiLlmConnection(session, model_version="gemini-4-live").send_realtime(types.ActivityStart())
    assert list(session.sent[0]) == ["activity_start"]
