"""Prevalence table and call shape from coded traces (free)."""

import json

import pytest
from shopeasy.evals.prevalence import coded_calls, length, prevalence, shape


def trace(path, runner, language, customer_lines, interrupted=0):
    ev = [{"call_id": path.stem, "kind": "call_started", "data": {"runner": runner, "caller_type": "person"},
           "at": "2026-12-09T10:00:00Z"}]  # fmt: skip
    for text in customer_lines:
        ev.append({"call_id": path.stem, "kind": "transcript", "data": {"role": "customer", "text": text},
                   "at": "2026-12-09T10:00:05Z"})  # fmt: skip
    ev += [{"call_id": path.stem, "kind": "sara_turn", "data": {"interrupted": True}, "at": "2026-12-09T10:00:06Z"}
           ] * interrupted  # fmt: skip
    ev.append({"call_id": path.stem, "kind": "call_ended", "data": {"language": language},
               "at": "2026-12-09T10:01:00Z"})  # fmt: skip
    path.write_text("\n".join(json.dumps(e) for e in ev))
    return path.name


def test_each_call_counts_once_per_mode_in_every_slice(tmp_path):
    labels = {"modes": ["answers_alone", "waiting_talk"], "calls": [
        {"trace": trace(tmp_path / "a.jsonl", "real", "darija", ["salam", "fin wsal", "wakha"], 1),
         "round": 1, "intent": "late", "modes": ["answers_alone", "waiting_talk"]},
        {"trace": trace(tmp_path / "b.jsonl", "simulated", "darija", ["salam", "bghit nrje3"]),
         "round": 2, "intent": "return", "modes": ["waiting_talk"]},
    ]}  # fmt: skip
    rows = coded_calls(labels, root=tmp_path)
    table = prevalence(rows, labels["modes"], "runner")
    assert "| answers_alone | 1/2 | 1/1 | 0/1 |" in table
    assert "| waiting_talk | 2/2 | 1/1 | 1/1 |" in table
    assert "| real | 1 | 3.0 | 1.3 | 5 | 1.0 | 0.0 |" in shape(rows)


def test_a_mode_missing_from_the_taxonomy_is_refused(tmp_path):
    labels = {
        "modes": ["answers_alone"],
        "calls": [
            {
                "trace": trace(tmp_path / "a.jsonl", "real", "en", ["hi"]),
                "round": 1,
                "intent": "x",
                "modes": ["typo"],
            }
        ],
    }
    with pytest.raises(AssertionError, match="typo"):
        coded_calls(labels, root=tmp_path)


@pytest.mark.parametrize(("turns", "bucket"), [(1, "0–1"), (2, "2–4"), (4, "2–4"), (5, "5–9"), (10, "10+")])
def test_call_length_buckets(turns, bucket):
    assert length(turns) == bucket
