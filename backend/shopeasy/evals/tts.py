"""French and English L3 clips from Gemini TTS (plan 8.2): the `tts` scenarios of l3_clips.yaml, one WAV per
customer turn in data/audio (16 kHz mono 16-bit, like the browser's microphone). Free on a free-tier key.

    uv run python -m shopeasy.evals.tts [--model gemini-3.8-flash-tts] [--force]
"""

from __future__ import annotations

import argparse
import re
import wave
from pathlib import Path

import numpy as np
from google import genai
from google.genai import types

from shopeasy.config import load_settings
from shopeasy.evals.l3 import load_clips

VOICES = ("Puck", "Leda", "Charon", "Aoede")  # callers' voices (Sara speaks with Kore), one per scenario


def to_16k(pcm: bytes, rate: int) -> bytes:
    """16-bit mono PCM at `rate` → 16 kHz.
    shortcut: linear interpolation without a low-pass filter (slight aliasing above 8 kHz, harmless for speech
    recognition); use a proper resampler if clips ever sound wrong."""
    x = np.frombuffer(pcm, "<i2").astype(np.float32)
    n = round(len(x) * 16000 / rate)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).round().astype("<i2").tobytes()


def speak(client: genai.Client, model: str, text: str, voice: str) -> bytes:
    response = client.models.generate_content(
        model=model,
        contents=f"Say it like a customer on a phone call: {text}",
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                )
            ),
        ),
    )
    blob = response.candidates[0].content.parts[0].inline_data
    rate = int(m.group(1)) if (m := re.search(r"rate=(\d+)", blob.mime_type or "")) else 24000
    return to_16k(blob.data, rate)


def generate(client, model: str, audio_dir: Path, force: bool = False) -> list[str]:
    """Writes the missing TTS clips; returns their names."""
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips = [c for c in load_clips() if c.source == "tts"]
    voice = {s: VOICES[i % len(VOICES)] for i, s in enumerate(dict.fromkeys(c.scenario for c in clips))}
    made = []
    for c in clips:
        path = audio_dir / f"{c.name}.wav"
        if path.exists() and not force:
            continue
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
            w.writeframes(speak(client, model, c.text, voice[c.scenario]))
        made.append(c.name)
        print(f"  {c.name} ({voice[c.scenario]})", flush=True)
    return made


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default="gemini-3.8-flash-tts")
    p.add_argument("--force", action="store_true", help="make every clip again")
    args = p.parse_args()
    settings = load_settings()
    made = generate(genai.Client(api_key=settings.google_api_key), args.model, settings.audio_dir, args.force)
    print(f"{len(made)} clips written to {settings.audio_dir}")


if __name__ == "__main__":
    main()
