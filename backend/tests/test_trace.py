"""One trace per call: every runner writes the same call log, and `load_trace` joins it."""

import dataclasses
import io
import json
import wave

import numpy as np
from shopeasy.brain.brain import ShopBrain
from shopeasy.brain.cli import open_call
from shopeasy.brain.fake_lm import demo_respond, scripted_lm
from shopeasy.config import load_settings
from shopeasy.core.limits import Limits
from shopeasy.evals.live_harness import run_live_scenario
from shopeasy.live.recording import CallRecorder
from shopeasy.observability.trace import brain_version, load_trace, retrieved

from tests.evals.test_live_harness import SCENARIO, sara


def only_trace(log_dir):
    (path,) = (log_dir / "calls").glob("*.jsonl")
    return load_trace(path)


async def test_a_text_call_leaves_one_trace_with_every_part(shop_db, tmp_path):
    settings = dataclasses.replace(load_settings(), db_path=shop_db, brain_model="openai/gpt-6.1-terra")
    fake, _ = scripted_lm(demo_respond)
    async with open_call(settings, lambda _: None, customer="C003", real=False, log_dir=tmp_path,
                         lm=fake, trace={"scenario": "demo"}) as tools:  # fmt: skip
        for words in ("where is my order", "is delivery free"):
            tools._emit("transcript", {"role": "customer", "text": words})
            tools.note_customer_turn()
            async for _ in tools.ask_brain(words, words, "en"):
                pass
    t = only_trace(tmp_path)
    assert (t["runner"], t["caller_type"], t["customer"]) == ("brain-text", "script", "C003")
    assert len(t["versions"]["brain"]) == 12 and t["versions"]["brain_model"] == fake.model
    assert t["ended"]["outcome"] == "resolved" and t["ended"]["customer_id"] == "C003"
    assert [x["turn"] for x in t["turns"]] == [1, 2]
    first, second = t["brain_turns"]
    assert first["turn"] == 1 and first["route"] and first["specialists"] == ["orders"]
    assert all(c["ms"] is not None for c in first["shop_calls"]) and first["answer"]["say"]
    assert all(c["served"] for c in first["lm"])  # the model id the provider served (12.2)
    faq = [c for c in second["shop_calls"] if c["tool"] == "search_faq"]
    assert faq and [r["rank"] for r in faq[0]["retrieved"]] == list(range(1, len(faq[0]["retrieved"]) + 1))
    states = {s["state"] for b in t["brain_turns"] for s in b["steps"]} | {s["state"] for s in t["steps"]}
    assert {"Hear", "Delegate", "Route", "Exec", "Retrieve", "Answer", "Gate", "Act"} <= states
    assert t["totals"]["lm_calls"] == t["ended"]["brain_llm_calls"] and t["totals"]["tokens"] > 0


async def test_a_synthetic_live_trace_looks_like_a_real_one(tmp_path):
    record = await run_live_scenario(SCENARIO, sara(), settle_s=0.15, turn_timeout_s=5, log_dir=tmp_path)
    assert record["error"] is None
    t = only_trace(tmp_path)
    assert (t["runner"], t["caller_type"]) == ("live-typed", "script")
    assert len(t["versions"]["sara"]) == 12 and t["versions"]["brain"] == "fixturebrain"
    assert [x["role"] for x in t["turns"]][:2] == ["sara", "customer"] and t["brain_turns"]
    assert any(r["dir"] == "out" and r["partial"] for r in t["raw"])  # Live's raw transcript chunks
    assert t["ended"]["customer_id"] == "C001"  # the footer, as a real call writes it


def test_retrieved_ids_keep_the_search_rank():
    out = json.dumps({"results": [{"faq_id": "F7"}, {"faq_id": "F2"}]})
    assert retrieved("search_faq", out) == [{"id": "F7", "rank": 1}, {"id": "F2", "rank": 2}]
    assert retrieved("search_products", json.dumps({"products": [{"product_id": 9}]})) == [
        {"id": 9, "rank": 1}
    ]
    assert retrieved("get_order", out) == [] and retrieved("search_faq", "not json") == []
    docs = json.dumps({"passages": [{"source": "06-warranty-and-repairs.md", "text": "..."}], "facts": []})
    assert retrieved("search_docs", docs) == [{"id": "06-warranty-and-repairs.md", "rank": 1}]


def test_the_brain_version_changes_with_a_prompt_and_not_with_the_lm():
    settings = load_settings()
    brain = ShopBrain(Limits.from_config(settings.limits))
    before = brain_version(brain)
    assert brain_version(ShopBrain(Limits.from_config(settings.limits))) == before
    brain.supervisor.signature = brain.supervisor.signature.with_instructions("Route the request.")
    assert brain_version(brain) != before


def test_the_recording_puts_both_sides_on_one_timeline(tmp_path):
    now = [0.0]
    rec = CallRecorder(tmp_path / "c.wav", clock=lambda: now[0])
    tone = lambda n, v: np.full(n, v, "<i2").tobytes()  # noqa: E731
    rec.caller(tone(1600, 100))  # 0.0–0.1 s
    now[0] = 1.0
    rec.caller(tone(1600, 200))  # a gap: the mic was muted, kept as silence → 1.0–1.1 s
    rec.sara(tone(24000, 300), "audio/pcm;rate=24000")  # 1 s at 24 kHz, queued from 1.0 s
    rec.sara(tone(24000, 400), "audio/pcm;rate=24000")  # plays after the first: 2.0–3.0 s
    now[0] = 2.5
    rec.interrupted()  # the caller barged in: the browser dropped the rest
    info = rec.save()
    assert info == {"file": "c.wav", "seconds": 2.5, "channels": ["caller", "sara"]}
    with wave.open(io.BytesIO((tmp_path / "c.wav").read_bytes())) as w:
        assert (w.getnchannels(), w.getframerate()) == (2, 16000)
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2)
    at = lambda s: x[int(s * 16000)]  # noqa: E731
    assert list(at(0.05)) == [100, 0] and list(at(0.5)) == [0, 0] and list(at(1.05)) == [200, 300]
    assert list(at(2.2)) == [0, 400] and len(x) == 40000
    assert CallRecorder(tmp_path / "empty.wav").save() is None


def test_late_work_remains_debuggable_without_becoming_a_caller_answer(tmp_path):
    from shopeasy.evals.modes.common import timeline

    rows = [
        ("call_started", {"schema": 2, "shop_date": "2026-12-01"}),
        ("transcript", {"role": "customer", "text": "where is my order?"}),
        ("waiting_line", {"language": "en", "text": "Checking."}),
        ("transcript", {"role": "customer", "text": "hello?"}),
        ("gate_flag", {"origin_turn": 1, "kind": "too_long"}),
        ("tool_call", {"tool": "recap_answer", "status": "recap", "say": "In transit."}),
        ("call_ended", {"outcome": "hung_up"}),
        ("brain_turn", {"origin_turn": 1, "answer": {"say": "Delivered."}}),
    ]
    path = tmp_path / "late.jsonl"
    path.write_text(
        "\n".join(
            json.dumps({"kind": k, "data": d, "call_id": "late", "at": "2026-12-15T12:00:00Z"})
            for k, d in rows
        )
    )
    trace = load_trace(path)
    assert trace["header"]["shop_date"] == "2026-12-01"
    assert trace["flags"][0]["reason"] == "too_long" and trace["flags"][0]["turn"] == 1
    (late,) = trace["brain_turns"]
    assert late["after_end"] and late["turn"] == 1 and late["line"] == 8
    entries = timeline(trace)
    assert entries[1]["text"] == "Checking."
    assert "In transit." in entries[-1]["text"]
    assert all(e["who"] != "brain" for e in entries)


def test_unfinished_lookup_marks_partial_evidence():
    import time

    from shopeasy.core.live_tools import _unfinished_turn

    calls = [{"tool": "get_order", "output": "a" * n} for n in (1000, 1001)]
    trace = _unfinished_turn("order", "order", "en", [], calls, time.perf_counter())
    assert [(c["output_chars"], c["truncated"]) for c in trace["shop_calls"]] == [(1000, False), (1001, True)]


def test_reply_speed_counts_every_reply_of_every_call(monkeypatch, tmp_path):
    from shopeasy.evals import monitoring

    waits = {"a": [1.0, 2.0, 9.0], "b": [], "c": [3.0]}
    monkeypatch.setattr(monitoring, "call_waits", lambda t, path: waits[path.stem])
    calls = [{"call_id": c, "ended": {"outcome": "hung_up"}, "duration_s": 60} for c in waits]
    product = monitoring._product(calls, tmp_path)
    assert (product["median_reply_s"], product["replies"], product["reply_calls"]) == (2.5, 4, 2)


def test_each_line_starts_where_it_is_heard_in_the_recording(tmp_path):
    import wave

    import numpy as np
    from shopeasy.live.recording import RATE, call_waits, line_starts, loudness, reply_waits

    def stamp(s):
        return f"2026-12-12T10:00:{s:06.3f}+00:00"

    audio = np.zeros((20 * RATE, 2), "<i2")
    for side, a, b in ((1, 0, 3), (0, 4, 4.5), (0, 8, 9), (0, 10, 12), (1, 13, 15)):  # 0 = caller, 1 = Sara
        audio[int(a * RATE) : int(b * RATE), side] = 5000
    path = tmp_path / "c.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(RATE)
        w.writeframes(audio.tobytes())
    sound = loudness(path)
    assert len(sound["sara"]) == 200 and sound["sara"][10] == 5000 and sound["caller"][10] == 0
    trace = {
        "started_at": stamp(0),
        "raw": [
            {"dir": "out", "at": stamp(0.1), "partial": True}, {"dir": "out", "at": stamp(3), "partial": False},
            {"dir": "in", "at": stamp(12.8), "partial": True}, {"dir": "out", "at": stamp(13), "partial": True},
            {"dir": "in", "at": stamp(15), "partial": False}, {"dir": "out", "at": stamp(15), "partial": False},
        ],
        "turns": [{"role": "sara", "at": stamp(3)}, {"role": "customer", "at": stamp(15)},
                  {"role": "sara", "at": stamp(15)}, {"role": "customer", "at": stamp(19)}],
    }  # fmt: skip
    # the caller's cough at 4 s is not their line, the 1 s breath at 9 s is; the last line was typed (no sound)
    assert line_starts(trace, sound) == [0.1, 8.0, 13.0, 19.0]
    assert line_starts(trace, None) == [0.1, 12.8, 13.0, 19.0]
    # they stopped at 12 s and Sara spoke at 13 s, although their text came at 15 s; nobody answered the last line
    turns = [t | {"start": s} for t, s in zip(trace["turns"], line_starts(trace, sound), strict=True)]
    assert reply_waits(turns, sound) == [None, 1.0, None, None]
    assert reply_waits(turns, None) == [None] * 4
    later = tmp_path / "later.wav"  # not saved yet: asked again once it is there, then kept
    assert call_waits(trace, later) == []
    later.write_bytes(path.read_bytes())
    assert call_waits(trace, later) == [1.0]
    later.unlink()
    assert call_waits(trace, later) == [1.0]
    # the caller speaks over Sara until 2 s, she stops at 2.5 s and answers at 4 s
    over = {"caller": [0] * 10 + [900] * 10 + [0] * 40, "sara": [900] * 25 + [0] * 15 + [900] * 20}
    said = [{"role": "customer", "start": 1.0}, {"role": "sara", "start": 5.0}]
    assert reply_waits(said, over) == [2.0, None]
    # Sara starts while they still speak: there is no wait to show
    assert reply_waits(said, over | {"caller": [0] * 10 + [900] * 50}) == [None, None]
    (tmp_path / "bad.wav").write_bytes(b"RIFF....WAVE")
    assert loudness(tmp_path / "bad.wav") is None and loudness(tmp_path / "none.wav") is None
