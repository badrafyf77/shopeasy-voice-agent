"""L4 review sheet (free): real call logs → only the calls with a signal, with a failure-log row and a stub."""

from datetime import UTC, datetime, timedelta

import yaml
from shopeasy.evals.review import load_calls, sheet, signals
from shopeasy.observability.events import EventBus, Observer


def test_only_calls_with_a_signal_are_listed_with_their_transcript_and_a_scenario_stub(tmp_path):
    obs = Observer(EventBus(), tmp_path)
    obs.emit("calm", "transcript", {"role": "customer", "text": "Salam"})
    obs.emit("calm", "tool_call", {"tool": "ask_brain", "status": "answered"})
    obs.emit("rough", "transcript", {"role": "customer", "text": "Ra9mi 0600140135"})
    obs.emit("rough", "transcript", {"role": "sara", "text": "Wach nti Salma?"})
    obs.emit("rough", "tool_call", {"tool": "confirm_identity", "status": "wait_for_answer"})
    obs.emit("rough", "transcript_flag", {"kind": "template_leak", "hard": False})
    obs.emit("rough", "brain_step", {"step": "fallback"})
    obs.emit("rough", "tool_call", {"tool": "ask_brain", "status": "answered", "offer_human": True})

    calls = load_calls(tmp_path, days=7)
    assert [c for c, _ in calls] == ["calm", "rough"]
    assert signals(dict(calls)["calm"]) == []
    assert signals(dict(calls)["rough"]) == [
        "confirm_identity: wait_for_answer",
        "transcript: template_leak",
        "provider fallback",
        "ask_brain: answered (offer a person)",
    ]
    text = sheet(calls, 7, "2026-12-06")
    assert (
        "2 calls, 1 with a signal" in text and "`calm`" not in text and "> **sara:** Wach nti Salma?" in text
    )
    stub = yaml.safe_load(text.split("```yaml\n")[1].split("```")[0])
    assert stub[0]["turns"] == [{"customer": "Ra9mi 0600140135", "gold_tools": []}]  # customer turns only
    assert (
        load_calls(tmp_path, days=7, now=datetime.now(UTC) + timedelta(days=8)) == []
    )  # older calls skipped
