from datetime import UTC, datetime

from shopeasy.evals.review_queue import actions, add_action, select_calls


def call(index, *, rule=False, judge=False, safety=False):
    return {
        "call_id": f"call-{index}", "ended_at": f"2026-12-11T12:{index:02d}:00Z",
        "ended": {"outcome": "resolved"}, "verdict": None, "turns": [],
        "monitoring": {"stage checks": {"fail": rule}, "session_success": {"fail": judge}},
        "flags": [{"hard": True}] if safety else [],
    }  # fmt: skip


def test_small_queue_includes_every_unreviewed_real_call():
    traces = [call(0), call(1, safety=True), call(2)]
    result = select_calls(traces, {"call-2": [{"verdict": "pass"}]}, datetime(2026, 12, 11, tzinfo=UTC), 10)
    assert [(item["call_id"], item["sample"]) for item in result] == [("call-1", "safety"), ("call-0", "all")]


def test_large_queue_reserves_random_calls_and_balances_failure_and_disagreement():
    traces = ([call(i, rule=True, judge=True) for i in range(18)]
              + [call(i, judge=True) for i in range(18, 36)]
              + [call(i) for i in range(36, 46)])  # fmt: skip
    now = datetime(2026, 12, 11, tzinfo=UTC)
    chosen = select_calls(traces, {}, now, 10)
    assert chosen == select_calls(list(reversed(traces)), {}, now, 10)
    assert len({row["call_id"] for row in chosen}) == 10
    assert [row["sample"] for row in chosen].count("failure") == 5
    assert [row["sample"] for row in chosen].count("uncertain") == 3
    assert [row["sample"] for row in chosen].count("random") == 2


def test_an_action_is_recorded_once_per_call(tmp_path):
    label = {"verdict": "pass", "at": "2026-12-11T12:00:00Z"}
    first = add_action(tmp_path, "call-1", "judge", label, "")
    assert add_action(tmp_path, "call-1", "judge", label, "") == first and first["split"] == "train"
    assert actions(tmp_path, "call-1") == [first] and actions(tmp_path, "call-2") == []
