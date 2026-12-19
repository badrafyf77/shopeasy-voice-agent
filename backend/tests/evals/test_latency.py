import json
from datetime import UTC, datetime, timedelta

from shopeasy.evals.latency import timings


def test_latency_joins_by_request_and_stops_at_hangup(tmp_path):
    path = tmp_path / "call.jsonl"
    start = datetime(2026, 12, 15, tzinfo=UTC)
    rows = [
        (0, "call_started", {}),
        (0.5, "greeting_sent", {}),
        (2, "transcript", {"role": "customer"}),
        (3, "lookup_started", {"request_id": "old"}),
        (5, "transcript", {"role": "customer"}),
        (5.5, "reply_audio_sent", {"origin_turn": 2}),
        (6, "lookup_started", {"request_id": "new"}),
        (7, "lookup_progress_sent", {"request_id": "new"}),
        (8, "tool_call", {"tool": "ask_brain", "request_id": "new", "origin_turn": 2, "status": "answered"}),
        (9, "reply_audio_sent", {"origin_turn": 2}),
        (10, "call_ended", {}),
        (11, "tool_call", {"tool": "ask_brain", "request_id": "old", "origin_turn": 1, "status": "answered"}),
    ]
    path.write_text(
        "".join(
            json.dumps({"kind": kind, "data": data, "at": (start + timedelta(seconds=ts)).isoformat()}) + "\n"
            for ts, kind, data in rows
        )
    )
    report = timings([path])
    assert report["lookup_outcomes"] == {"answered": 1}
    assert report["completed"] == 1
    assert {key: item["median"] for key, item in report["timings_s"].items()} == {
        "call_to_greeting_sent": 0.5,
        "lookup_to_progress_sent": 1,
        "lookup_to_result": 2,
        "result_to_reply_audio_sent": 1,
        "transcript_to_reply_audio_sent": 0.5,
    }
