"""Records Sara's waiting lines (change D, 2026-12-09) in her own Live voice, once: code plays them while the
brain works, so Sara never makes up fillers. Rerun only to change the lines or the voice.

    uv run python scripts/record_waiting_lines.py [darija-1 ...]   # all lines, or only those named
"""

import asyncio
import sys
from pathlib import Path

from google import genai
from google.genai import types
from shopeasy.config import load_settings
from shopeasy.live.waiting import LINES, PATH

VOICE = "Kore"  # live_run_config's voice


async def record(client: genai.Client, model: str, text: str) -> bytes:
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=VOICE))
        ),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        system_instruction="You read lines aloud for a Moroccan shop's phone line, warmly and calmly, at a natural "
        "pace. Say exactly the line you are given, nothing before or after it.",
    )
    pcm, heard = b"", ""
    async with client.aio.live.connect(model=model, config=config) as session:
        await session.send_client_content(
            turns=types.Content(role="user", parts=[types.Part(text=f"Say exactly: {text}")])
        )
        async for msg in session.receive():
            sc = msg.server_content
            if sc and sc.model_turn:
                for part in sc.model_turn.parts or []:
                    if part.inline_data and part.inline_data.data:
                        pcm += part.inline_data.data
            if sc and sc.output_transcription and sc.output_transcription.text:
                heard += sc.output_transcription.text
            if sc and sc.turn_complete:
                break
    print(f"{len(pcm) / 48000:.1f}s  asked: {text}  heard: {heard}")
    return pcm


async def main() -> None:
    s = load_settings()
    client = genai.Client(api_key=s.google_api_key, http_options=types.HttpOptions(api_version="v1beta"))
    PATH.mkdir(exist_ok=True)
    for (language, stage), text in LINES.items():
        if sys.argv[1:] and f"{language}-{stage}" not in sys.argv[1:]:
            continue
        Path(PATH / f"{language}-{stage}.pcm").write_bytes(await record(client, s.live_model, text))


if __name__ == "__main__":
    asyncio.run(main())
