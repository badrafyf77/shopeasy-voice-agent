from shopeasy.evals.l3 import load_clips


def test_the_clip_list_covers_every_turn_of_the_listed_scenarios():
    clips = load_clips()
    recorded = [c for c in clips if c.source == "recorded"]
    assert len(recorded) == 36 and {c.language for c in recorded} == {"darija"}
    assert {c.language for c in clips if c.source == "tts"} == {"fr", "en"}
    assert len({c.name for c in clips}) == len(clips)
    assert sum(c.noisy for c in clips) == 5
    first = next(c for c in clips if c.name == "order-darija-04-t0")
    assert first.noisy and "0603216312" in first.text


def test_tts_writes_every_missing_french_and_english_clip_at_16_khz(tmp_path):
    import struct
    import wave
    from types import SimpleNamespace

    from shopeasy.evals.tts import generate, to_16k

    assert len(to_16k(struct.pack("<h", 100) * 2400, 24000)) == 1600 * 2  # 0.1 s at 24 kHz → 16 kHz
    asked = []

    def generate_content(model, contents, config):
        asked.append((contents, config.speech_config.voice_config.prebuilt_voice_config.voice_name))
        blob = SimpleNamespace(data=struct.pack("<h", 100) * 2400, mime_type="audio/L16;codec=pcm;rate=24000")
        return SimpleNamespace(
            candidates=[SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(inline_data=blob)]))]
        )

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    (tmp_path / "faq-fr-01-t0.wav").write_bytes(b"kept")  # existing clips are not made again
    made = generate(client, "fake-tts", tmp_path)
    tts = [c for c in load_clips() if c.source == "tts"]
    assert len(made) == len(tts) - 1 and "faq-fr-01-t0" not in made
    assert any("zéro, zéro" in text for text, _ in asked)  # tts_text: the number spelled out for the voice
    assert len({voice for _, voice in asked}) > 1 and "0639850083" in " ".join(text for text, _ in asked)
    with wave.open(str(tmp_path / made[0]) + ".wav") as w:
        assert (w.getframerate(), w.getnchannels(), w.getnframes()) == (16000, 1, 1600)
