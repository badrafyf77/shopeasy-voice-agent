"""Your 15 labels (plan 10.3, free): a fixed stratified pick, interrupted sessions resume, agreement report."""

from collections import Counter

from shopeasy.evals.relabel import pick, relabel, report


def test_pick_is_fixed_and_mostly_darija():
    items = pick()
    assert len(items) == 15 and [i["item"] for i in items] == [i["item"] for i in pick()]
    assert Counter((i["kind"], i["language"]) for i in items)[("live", "darija")] == 7


def test_labeling_can_stop_and_resume_and_the_report_compares_you_with_labels_and_judges(tmp_path):
    out = tmp_path / "relabels.jsonl"
    answers = iter(["y", "because", "q"])  # one item, then stop
    assert relabel(ask=lambda _: next(answers), say=lambda _: None, out=out) == 1
    assert relabel(ask=lambda _: "y" if not _.startswith("why") else "", say=lambda _: None, out=out) == 15
    text = report(out)
    assert "15 items labeled by you" in text and "| language_ok | darija | 7 |" in text
    assert "| grounded |" in text and "| resolved |" in text
