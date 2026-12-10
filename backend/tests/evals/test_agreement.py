"""Darija agreement, you against yourself (plan 14.4, decision 0013, free): κ, the fixed pick, the week between
the two passes, the sheet of changed labels, and the anchor-set drift check (14.6)."""

import json
from datetime import UTC, datetime, timedelta

import pytest
import yaml
from shopeasy.evals import agreement
from shopeasy.evals.agreement import band, kappa


def test_kappa_matches_the_hand_computation_and_the_constant_edge_case():
    # P_o = 0.75, P_e = 0.5·0.25 + 0.5·0.75 = 0.5, κ = (0.75 − 0.5) / 0.5
    assert kappa([True, True, False, False], [True, False, False, False]) == pytest.approx(0.5)
    assert kappa([False] * 5, [False] * 5) == 1.0  # P_e = 1: the book's edge case
    assert kappa([True, False], [False, True]) == pytest.approx(-1.0)
    assert (band(0.65), band(0.5), band(-0.1), band(0.9)) == (
        "substantial",
        "moderate",
        "poor",
        "almost perfect",
    )


def _calls(folder):
    from shopeasy.observability.events import EventBus, Observer

    obs = Observer(EventBus(), folder)
    lines = ["Salam, bonjour, معكم سارة", "Marhba Sid Karim. Bach n3wnk, 3afak", "كنقلب على معلومات الطلبية ديالك.",
             "الطلبية ديالك معطلة، كنعتذر.", "Parfait, comment je peux vous aider ?", "كنقلب على معلومات الطلبية ديالك."]  # fmt: skip
    obs.emit("c-1", "call_started", {"runner": "real", "caller_type": "person"})
    for i, text in enumerate(lines):
        obs.emit("c-1", "transcript", {"role": "customer", "text": f"سلام {i}"})
        obs.emit("c-1", "transcript", {"role": "sara", "text": text})
    obs.emit("c-1", "call_ended", {"language": "darija"})
    return (folder / "calls",)


def test_pick_is_fixed_dedups_lines_and_keeps_the_caller_line(tmp_path):
    sources = _calls(tmp_path)
    items = agreement.pick(1, sources, {"mixed": 2, "waiting": 5, "other": 5})
    assert items == agreement.pick(1, sources, {"mixed": 2, "waiting": 5, "other": 5})
    assert len(items) == 5  # the repeated waiting line counts once
    assert {i["stratum"] for i in items if "n3wnk" in i["sara"] or "سارة" in i["sara"]} == {"mixed"}
    assert all(i["caller"].startswith("سلام") for i in items)


@pytest.fixture
def round1(tmp_path, monkeypatch):
    monkeypatch.setattr(agreement, "AGREEMENT", tmp_path)
    folder = tmp_path / "round-1"
    folder.mkdir()
    items = [{"id": f"i{n}", "source": f"c#{n}", "stratum": "other", "caller": "سلام", "sara": f"line {n}"}
             for n in range(1, 5)]  # fmt: skip
    (folder / "items.yaml").write_text(yaml.safe_dump({"items": items}, allow_unicode=True))
    return folder


def test_pass_two_waits_a_week_and_the_report_lists_what_changed(round1):
    t0 = datetime(2026, 12, 10, tzinfo=UTC)
    answers = iter(["n", "-", "", "q"])  # one item, then stop: it resumes later
    assert agreement.label(1, 1, ask=lambda _: next(answers), say=lambda _: None, now=lambda: t0) == 1
    assert agreement.label(1, 1, ask=lambda p: "" if p.startswith("why") else "y", say=lambda _: None,
                           now=lambda: t0) == 4  # fmt: skip
    with pytest.raises(SystemExit, match="a week after pass 1"):
        agreement.label(1, 2, ask=lambda _: "n", say=lambda _: None, now=lambda: t0 + timedelta(days=6))
    shown = []
    assert agreement.label(1, 2, ask=lambda p: "" if p.startswith("why") else "y", say=shown.append,
                           now=lambda: t0 + timedelta(days=7)) == 4  # fmt: skip
    assert not any("pass 1" in s and "Fail" in s for s in shown)  # pass 1 is never shown
    first = next(json.loads(x) for x in (round1 / "pass-1.jsonl").read_text().splitlines())
    draft = {"id": first["id"], "wrong_language": False, "darija_unnatural": True}
    (round1 / "claude.jsonl").write_text(json.dumps(draft) + "\n")  # pass 1 was a correction of this draft
    text = agreement.report(1)
    assert "| wrong_language | 1/1, κ 1.00 | 0/1, κ 0.00 |" in text  # the draft vs each pass
    assert "## The sheet: 1 items whose label changed" in text
    assert f"### {first['id']}" in text and "**wrong_language**: pass 1 Pass, pass 2 Fail" in text
    assert "| darija_unnatural | 3 | 100% | 1.00 |" in text  # the n/a pair is left out


def test_anchor_compares_your_first_label_with_one_a_week_later(tmp_path, monkeypatch):
    anchors = tmp_path / "anchor_set.yaml"
    anchors.write_text(
        yaml.safe_dump(
            {"calls": [{"call_id": "aaaaaaaa-1", "why": "x"}, {"call_id": "bbbbbbbb-2", "why": "y"}]}
        )
    )
    monkeypatch.setattr(agreement, "ANCHORS", anchors)
    reviews = tmp_path / "reviews.jsonl"
    rows = [{"call_id": "aaaaaaaa-1", "verdict": "fail", "modes": ["echo"], "at": "2026-12-01T10:00:00+00:00"},
            {"call_id": "aaaaaaaa-1", "verdict": "fail", "at": "2026-12-02T10:00:00+00:00"},  # same week: an edit
            {"call_id": "aaaaaaaa-1", "verdict": "pass", "modes": ["echo"], "at": "2026-12-09T10:00:00+00:00"}]  # fmt: skip
    reviews.write_text("".join(json.dumps(r) + "\n" for r in rows))
    text = agreement.anchor(reviews)
    assert "aaaaaaaa: fail [] → pass ['echo']  **changed**" in text  # the first sitting's last edit counts
    assert "bbbbbbbb (y): not relabelled yet" in text and "1 changed" in text
