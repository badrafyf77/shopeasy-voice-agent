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
            say("Salam, bonjour! Ana Sara.")
            if sent.text == GREETING_CUE
            else say("Mrhba, labas?")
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
