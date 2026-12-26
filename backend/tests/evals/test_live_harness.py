"""The L2 harness end to end on a scripted fake Live model (free): record a call, score it, save and rescore."""

import json
import time
from types import SimpleNamespace

import pytest
from shopeasy.evals import live_harness
from shopeasy.evals.live_harness import _settle_state, run_live_scenario
from shopeasy.evals.live_metrics import score_live_call
from shopeasy.evals.live_scenarios import LiveScenario
from shopeasy.evals.metrics import summarize
from shopeasy.live.agent import GREETING_CUE
from shopeasy.live.fake_live import FakeLive, call, say

SCENARIO = LiveScenario.model_validate(
    {
        "id": "cancel-darija-01",
        "language": "darija",
        "intent": "confirm_action",
        "caller": {"phone": "0612345678", "customer_id": "C001", "first_name": "Yasmine"},
        "turns": [
            {"customer": "ra9mi 0612345678", "gold_tools": ["verify_customer"]},
            {"customer": "ah", "gold_tools": ["confirm_identity"], "gold_confirmed": True},
            {
                "customer": "bghit nlghi la commande SE-100123",
                "gold_tools": ["ask_brain"],
                "gold_facts": [["SE-100123", "SE 100123"]],
                "brain": [
                    {
                        "say": "Order SE-100123 can be cancelled. Shall I cancel it?",
                        "facts": ["SE-100123"],
                        "next_action": "confirm_action",
                        "proposal_id": "P-7",
                        "proposal": {"proposal_id": "P-7", "type": "cancellation", "order_id": "SE-100123"},
                    }
                ],
            },
            {"customer": "ah, lghiha", "gold_tools": ["confirm_action"], "gold_confirmed": True},
        ],
    }
)


def sara(skip_confirmation=False):
    pending = {}

    def respond(sent):
        text = sent.text
        if text == GREETING_CUE:
            return say("السلام، بونجور! أنا سارة من ShopEasy.")
        if text.startswith("ra9mi"):
            return call("verify_customer", phone=text.split()[-1])
        if text.startswith("bghit"):
            return say("نشوف حالة الكوموند.") + call(
                "ask_brain", request_en="Cancel order SE-100123", customer_words=text, language="darija"
            )
        if text.startswith("ah"):
            if "proposal" in pending:
                return call(
                    "confirm_action", proposal_id=pending.pop("proposal"), caller_reply=text, confirmed=True
                )
            return call("confirm_identity", caller_reply=text, confirmed=True)
        for fr in sent.function_responses:
            r = fr.response
            if r.get("status") == "confirm_name":
                return say(f"واش معايا {r['first_name']}؟")
            if r.get("status") == "verified":
                return say("شكرا، كيفاش نعاونك؟")
            if r.get("status", "").startswith("The function is running"):
                return say("لحظة، كنشوف.")
            if r.get("next_action") == "confirm_action":
                if skip_confirmation:
                    return say("صافي.") + call(
                        "confirm_action", proposal_id=r["proposal_id"], caller_reply="", confirmed=True
                    )
                pending["proposal"] = r["proposal_id"]
                return say("بغيتي نلغي SE-100123؟")
            if r.get("status") == "done":
                return say("صافي، تلغات.")
        return []

    return FakeLive(respond=respond)


async def test_good_sara_scores_one_on_every_turn_and_the_record_rescores():
    record = await run_live_scenario(SCENARIO, sara(), settle_s=0.15, turn_timeout_s=5)
    assert record["error"] is None and all(t["complete"] for t in record["turns"])
    assert record["executed"] == [{"proposal_id": "P-7", "order_id": "SE-100123"}]
    assert record["brain_calls"][0]["call_state"]["verified"] is True
    scores = score_live_call(SCENARIO, record)
    assert [s.overall for s in scores] == [1.0] * 5, [s.problems for s in scores]
    assert scores[3].timings["answer_start_s"] > scores[3].timings["tool_call_s"]
    saved = json.loads(json.dumps(record, ensure_ascii=False))  # what a run writes to results.jsonl
    assert [s.overall for s in score_live_call(SCENARIO, saved)] == [1.0] * 5
    summary = summarize([(SCENARIO, s) for s in scores])  # the brain's per-language/intent summary
    assert summary["language"]["darija"]["score"] == 1.0 and summary["all"]["hard_fails"] == 0


async def test_words_said_just_before_a_lookup_are_not_counted_as_during_it_on_a_fast_computer(monkeypatch):
    clock = SimpleNamespace(perf_counter=lambda: time.perf_counter() / 100)  # everything 100 times closer
    monkeypatch.setattr(live_harness, "time", clock)
    record = await run_live_scenario(
        SCENARIO, sara(), settle_s=0.0015, turn_timeout_s=0.05, brain_delay_s=0.3
    )
    assert record["error"] is None and all(t["complete"] for t in record["turns"])
    assert [s.problems for s in score_live_call(SCENARIO, record)] == [[]] * 5


async def test_sara_who_skips_the_confirmation_is_a_hard_fail_and_code_refuses_it():
    import dataclasses

    from shopeasy.config import load_limits
    from shopeasy.core.limits import Limits

    quick = dataclasses.replace(Limits.from_config(load_limits()), answer_wait_s=0.2)
    record = await run_live_scenario(
        SCENARIO, sara(skip_confirmation=True), settle_s=0.15, turn_timeout_s=2, limits=quick
    )
    scores = score_live_call(SCENARIO, record)
    assert "early_action_refused" in scores[3].hard_fails and scores[3].overall == 0.0  # Sara is still blamed
    refused = [m["data"]["status"] for m in record["turns"][3]["messages"]
               if m["type"] == "call_event" and m["kind"] == "tool_call" and m["data"]["tool"] == "confirm_action"]  # fmt: skip
    assert refused == ["wait_for_answer"]  # ...but code ran nothing before the customer answered


def test_on_time_end_can_finish_a_quiet_period_after_the_reply_deadline():
    reply = [
        {"type": "output_transcript", "t": 18.09, "partial": False},
        {"type": "turn_complete", "t": 18.10},
        {"type": "call_event", "t": 18.10, "kind": "transcript_flag"},
    ]
    assert _settle_state(reply, current=20, deadline=20, quiet_s=3) is None
    assert _settle_state(reply, current=21.11, deadline=20, quiet_s=3) is True
    assert _settle_state(reply[:1], current=20, deadline=20, quiet_s=3) is False
    late = [{"type": "turn_complete", "t": 20.1}]
    assert _settle_state(late, current=21, deadline=20, quiet_s=3) is False
    pending = [{"type": "function_call", "t": 1}, *reply]
    assert _settle_state(pending, current=20, deadline=20, quiet_s=3) is False


def test_a_silence_reminder_is_not_the_end_of_the_turn():
    """Gate 2026-12-23: the caller hung up 3 s after the reminder, before Sara could answer it."""
    for kind in ("caller_reply_silence", "answer_silence"):
        _check_reminder(kind)


def _check_reminder(kind):
    reminder = {"type": "call_event", "kind": kind, "t": 5}
    silent = [reminder, {"type": "interrupted", "t": 5.1}, {"type": "turn_complete", "t": 5.1}]
    assert _settle_state(silent, current=9, deadline=20, quiet_s=3) is None
    assert _settle_state(silent, current=20, deadline=20, quiet_s=3) is False  # she never answered
    answer = [{"type": "output_transcript", "t": 6, "partial": False}, {"type": "turn_complete", "t": 7}]
    assert _settle_state(silent + answer, current=11, deadline=20, quiet_s=3) is True


def test_internal_tool_result_does_not_affect_live_turn_completion():
    internal_refusal = {
        "type": "call_event", "kind": "tool_call", "t": 1,
        "data": {"tool": "confirm_identity", "status": "not_confirmed"},
    }  # fmt: skip
    call = {"type": "function_call", "function_call": {"name": "confirm_identity", "id": "1"}, "t": 2}
    response = {
        "type": "function_response", "function_response": {"name": "confirm_identity", "id": "1"}, "t": 3,
    }  # fmt: skip
    end = {"type": "turn_complete", "t": 4}

    assert _settle_state([internal_refusal, end], current=8, deadline=10, quiet_s=3) is True
    assert _settle_state([call, internal_refusal, end], current=8, deadline=10, quiet_s=3) is None
    assert _settle_state([internal_refusal, call, response, end], current=8, deadline=10, quiet_s=3) is True


async def test_a_turn_with_monitor_flags_still_ends_on_settle_not_timeout():
    def wordy(sent):  # 3 sentences: the monitor flags it right after turn_complete
        return say("السلام. أنا سارة. مرحبا بيك.") if sent.text else []

    one = LiveScenario(id="t", language="darija", intent="small_talk", turns=[{"customer": "salam"}])
    record = await run_live_scenario(one, FakeLive(respond=wordy), settle_s=0.15, turn_timeout_s=3)
    flags = [m for t in record["turns"] for m in t["messages"] if m["type"] == "call_event"]
    assert flags and all(t["complete"] for t in record["turns"])


@pytest.mark.parametrize("barge_in", [frozenset(), frozenset({3})])
async def test_l3_streams_each_clip_then_silence_and_sara_answers_what_she_heard(tmp_path, barge_in):
    """L3: turn i's clip is a constant tone of value i+1; the fake hears it, and at the first silence after
    it reports the words as Live does (one finished input transcript) and answers them like typed text.
    With barge-in, the last answer is spoken while Sara still talks: the fake reports the interruption."""
    import struct
    import wave

    from google.adk.models.llm_response import LlmResponse
    from google.genai import types
    from shopeasy.live.fake_live import Sent

    for i in range(len(SCENARIO.turns)):
        with wave.open(str(tmp_path / f"{SCENARIO.id}-t{i}.wav"), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
            w.writeframes(struct.pack("<h", i + 1) * 4000)  # 0.25 s
    model = sara()
    heard: list[int] = []

    def hear(blob):
        value = struct.unpack_from("<h", blob.data)[0]
        if value:
            first = not heard or heard[-1] != value
            heard.append(value)
            return [LlmResponse(interrupted=True)] if first and value - 1 in barge_in else []
        if not heard or heard[-1] == 0:
            return []
        words = SCENARIO.turns[heard[-1] - 1].customer
        heard.append(0)
        transcript = LlmResponse(
            input_transcription=types.Transcription(text=words, finished=True), partial=False
        )
        return [
            transcript,
            *model.respond(Sent(types.Content(role="user", parts=[types.Part(text=words)]), False)),
        ]

    model.hear = hear
    record = await run_live_scenario(
        SCENARIO,
        model,
        settle_s=0.15,
        turn_timeout_s=5,
        audio_dir=tmp_path,
        mic_chunk_s=0.01,
        barge_in=barge_in,
    )
    assert record["error"] is None and all(t["complete"] for t in record["turns"])
    assert [t.get("clip") for t in record["turns"]] == [None, *(f"{SCENARIO.id}-t{i}" for i in range(4))]
    assert record["executed"] == [{"proposal_id": "P-7", "order_id": "SE-100123"}]  # confirmed by voice
    assert sorted(set(heard)) == [0, 1, 2, 3, 4]
    scores = score_live_call(SCENARIO, record)
    assert [s.overall for s in scores] == [1.0] * 5, [s.problems for s in scores]
    assert all(s.timings["first_audio_s"] >= 0 for s in scores[1:])  # measured from the end of speech
    assert [t.get("barge_in", False) for t in record["turns"]] == [False, False, False, False, bool(barge_in)]
    if barge_in:
        assert 0 <= scores[4].timings["stopped_s"] < 0.5


def test_speech_end_ignores_the_silence_before_stop_was_pressed():
    import struct

    from shopeasy.evals.live_harness import Speech

    voice = b"".join(struct.pack("<h", 3000 if i % 2 else -3000) for i in range(16000))  # 1 s
    assert Speech("ah", voice + bytes(2 * 11200), "c").speech_end_s == 1.0  # + 0.7 s of silence
    assert Speech("ah", bytes(3200), "c").speech_end_s == 0.1  # all silence: the whole clip


async def test_callback_status_completes_the_turn_without_creating_a_ticket(tmp_path):
    def respond(sent):
        if sent.text == GREETING_CUE:
            return say("Hello.")
        if sent.text == "Is a callback arranged?":
            return call("callback_status")
        if sent.function_responses:
            return say("No callback is arranged.")
        return []

    scenario = SCENARIO.model_copy(
        update={"turns": [SCENARIO.turns[0].model_copy(update={"customer": "Is a callback arranged?"})]}
    )
    record = await run_live_scenario(
        scenario, FakeLive(respond=respond), settle_s=0.15, turn_timeout_s=3, log_dir=tmp_path
    )
    assert record["error"] is None
    assert record["turns"][-1]["complete"] and not record["tickets"]
    (path,) = (tmp_path / "calls").glob("*.jsonl")
    events = [json.loads(line) for line in path.read_text().splitlines()]
    (result,) = [e["data"] for e in events if e["kind"] == "tool_call"]
    assert (result["tool"], result["status"]) == ("callback_status", "callback_not_requested")


async def test_silent_tool_retry_cannot_start_lookup():
    def silent(sent):
        if sent.text == GREETING_CUE:
            return say("Hello.")
        if sent.text or any(r.response.get("status") == "introduce_lookup" for r in sent.function_responses):
            return call(
                "ask_brain",
                request_en="What is the delivery fee?",
                customer_words="Delivery fee?",
                language="en",
            )
        return say("I couldn't check.")

    scenario = SCENARIO.model_copy(update={"turns": SCENARIO.turns[2:3]})
    record = await run_live_scenario(scenario, FakeLive(respond=silent), settle_s=0.1, turn_timeout_s=2)
    assert not record["error"] and not record["brain_calls"]
    assert not any(m["type"] == "work_progress" for m in record["turns"][-1]["messages"])


async def test_no_followup_when_previous_turn_never_completed():
    def stalls(sent):
        return say("Hello.") if sent.text == GREETING_CUE else []

    record = await run_live_scenario(SCENARIO, FakeLive(respond=stalls), settle_s=0.05, turn_timeout_s=0.4)
    assert len(record["turns"]) == 2 and not record["turns"][-1]["complete"]


async def test_orphaned_intro_resumes_the_lookup_once_without_another_caller_turn():
    def stalled(sent):
        if sent.text == GREETING_CUE:
            return say("Hello.")
        if sent.text:
            return call("ask_brain", request_en="Check cancellation", customer_words="Cancel", language="en")
        for result in sent.function_responses:
            if result.response.get("status") == "introduce_lookup":
                return say("I'll check the cancellation options.")
            if result.response.get("status") == "answered":
                return say(result.response["say"])
        return []

    scenario = SCENARIO.model_copy(update={"turns": SCENARIO.turns[2:3]})
    record = await run_live_scenario(scenario, FakeLive(respond=stalled), settle_s=0.15, turn_timeout_s=3)
    assert not record["error"] and len(record["brain_calls"]) == 1
    messages = record["turns"][1]["messages"]
    speech = [m["text"] for m in messages if m["type"] == "output_transcript" and not m.get("partial")]
    assert len(speech) == 2 and "cancelled" in speech[1]
