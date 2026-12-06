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
