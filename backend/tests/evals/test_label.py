import json

from shopeasy.brain.fake_lm import message, scripted_lm
from shopeasy.evals.label import agreement_report, judge_labels, label, load_labels


def results(tmp_path):
    rows = [
        {"item": f"faq-en-0{i}#0", "language": "en", "intent": "faq", "customer_words": "how long?",
         "request_en": "How long is delivery?", "data": "[]", "live": {"say": "2 to 4 days."}}
        for i in range(3)
    ]  # fmt: skip
    path = tmp_path / "run" / "results.jsonl"
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_labeling_appends_and_resumes(tmp_path):
    labels = tmp_path / "labels.jsonl"
    answers = iter(["y", "n", "no data looked up", "s", "y"])  # label one, skip the next, stop
    assert label(results(tmp_path), lambda _: next(answers), lambda _: None, labels) == 1
    [lab] = load_labels(labels)
    assert (lab["item"], lab["grounded"], lab["resolved"], lab["reason"]) == (
        "faq-en-00#0",
        True,
        False,
        "no data looked up",
    )
    answers = iter(["n", "y", "invented", "q", "y"])  # resumes after the labeled item
    assert label(results(tmp_path), lambda _: next(answers), lambda _: None, labels) == 1
    assert [x["item"] for x in load_labels(labels)] == ["faq-en-00#0", "faq-en-01#0"]


async def test_judges_run_on_labels_and_report_agreement():
    def respond(body):
        field = "resolved" if "customer_words" in json.dumps(body) else "grounded"  # resolved also gets data
        return [message(f"[[ ## plan ## ]]\nchecked\n\n[[ ## {field} ## ]]\nTrue\n\n[[ ## completed ## ]]")]

    lm, _ = scripted_lm(respond)
    labs = [{"item": "a#0", "language": "en", "customer_words": "x", "request_en": "x", "data": "[]", "answer": "a",
             "grounded": True, "resolved": False, "reason": "vague"}]  # fmt: skip
    verdicts = await judge_labels(labs, lm)
    json.dumps(verdicts)  # saved to disk as-is: reasoning must be plain text
    assert verdicts["a#0"]["grounded"] is True and verdicts["a#0"]["resolved"] is True
    report = agreement_report(labs, verdicts)
    assert "| en | 1 | 100% ✓ |" in report and "| en | 1 | 0% ✗ |" in report and "a#0** resolved" in report
