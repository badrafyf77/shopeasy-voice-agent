"""The Live run command on the fake model (free): the dataset is valid, the split is locked and has Darija
everywhere, runs are saved per call, and a rescore reproduces the summary."""

import argparse
import json
from collections import Counter

from shopeasy.evals.live_run import DATASET, SPLITS, run, score_run
from shopeasy.evals.live_scenarios import load_live
from shopeasy.evals.split import check_locked
from shopeasy.live.agent import GREETING_CUE
from shopeasy.live.fake_live import FakeLive, say


def test_dataset_is_valid_and_the_split_is_locked_with_darija_in_every_split():
    scenarios = load_live(DATASET)
    splits = json.loads(SPLITS.read_text())
    check_locked(scenarios, splits)
    lang = {s.id: s.language for s in scenarios}
    assert sorted(i for k in ("train", "val", "test") for i in splits[k]) == sorted(lang)
    assert all(Counter(lang[i] for i in splits[k])["darija"] >= 3 for k in ("train", "val", "test"))
    assert Counter(s.language for s in scenarios).most_common(1)[0][0] == "darija"


async def test_run_saves_each_call_and_rescore_matches(tmp_path):
    def polite(sent):  # greets, then only small talk: right for small talk, wrong for everything else
        return (
            say("السلام، بونجور! أنا سارة.")
            if sent.text == GREETING_CUE
            else say("مرحبا، لاباس؟")
            if sent.text
            else []
        )

    args = argparse.Namespace(dataset=DATASET, split="", ids="talk-darija-01,faq-fr-01", limit=0, judges=False,
                              concurrency=2, settle=0.1, reports=tmp_path, model=None)  # fmt: skip
    out = await run(args, model=FakeLive(respond=polite))
    records = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert sorted(r["scenario"] for r in records) == ["faq-fr-01", "talk-darija-01"]
    first = json.loads((out / "summary.json").read_text())["summary"]
    assert first["intent"]["small_talk"]["score"] == 1.0 and first["intent"]["faq_relay"]["score"] < 1.0
    assert "faq-fr-01#1" in (out / "report.md").read_text()
    by_id = {s.id: s for s in load_live(DATASET)}
    assert score_run(out, by_id) == first


def test_agreement_report_reads_saved_verdicts(tmp_path):
    from shopeasy.evals.live_run import agreement_report

    run = tmp_path / "live-x"
    run.mkdir()
    record = {"scenario": "s", "judges": {"1": {"language_ok": True}, "2": {"language_ok": False}}}
    (run / "results.jsonl").write_text(json.dumps(record) + "\n")
    labels = [
        {"item": "live-x/s#1", "language": "darija", "language_ok": True, "by": "Claude"},
        {
            "item": "live-x/s#2",
            "language": "darija",
            "language_ok": True,
            "reason": "Darija reply",
            "facts_ok": True,
        },
    ]
    path = tmp_path / "labels.jsonl"
    path.write_text("".join(json.dumps(x) + "\n" for x in labels))
    report = agreement_report(path, tmp_path)
    assert "| darija | 2 | 50% ✗ |" in report and "live-x/s#2** label True, judge False" in report
    assert "1/1 = 100%" in report


async def test_audio_run_speaks_only_the_scenarios_whose_clips_are_on_disk(tmp_path, monkeypatch):
    import struct
    import wave

    audio = tmp_path / "audio"
    audio.mkdir()
    with wave.open(str(audio / "order-darija-04-t0.wav"), "wb") as w:  # one clip of a 3-clip scenario
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(struct.pack("<h", 1) * 1600)
    with wave.open(str(audio / "human-darija-01-t0.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(struct.pack("<h", 1) * 1600)
    monkeypatch.setenv("SHOPEASY_AUDIO_DIR", str(audio))
    spoke = []

    def hear(blob):
        loud = any(blob.data)
        if loud or not spoke or spoke[-1] == "answered":
            spoke.append("talking") if loud else None
            return []
        spoke.append("answered")
        return say("Wakha, ghadi n3iyet l chi wahed.")

    model = FakeLive(
        respond=lambda s: say("السلام، بونجور! أنا سارة.") if s.text == GREETING_CUE else [], hear=hear
    )
    args = argparse.Namespace(dataset=DATASET, split="", ids="", limit=0, judges=False, audio=True,
                              concurrency=1, settle=0.1, reports=tmp_path, model=None)  # fmt: skip
    out = await run(args, model=model)
    assert out.name.startswith("l3-")
    records = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert [r["scenario"] for r in records] == ["human-darija-01"]
    assert records[0]["turns"][1]["clip"] == "human-darija-01-t0" and spoke[-1] == "answered"
    summary = json.loads((out / "summary.json").read_text())
    assert summary["level"] == "L3" and "digit_capture" in summary["summary"]
    assert "# Live L3 run" in (out / "report.md").read_text()
