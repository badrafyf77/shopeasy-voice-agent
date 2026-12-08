"""The L2 harness end to end on a scripted fake Live model (free): record a call, score it, save and rescore."""

import json

import pytest
from shopeasy.evals.live_harness import run_live_scenario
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
            return say("Salam, bonjour! Ana Sara men ShopEasy.")
        if text.startswith("ra9mi"):
            return call("verify_customer", phone=text.split()[-1])
        if text.startswith("bghit"):
            return call(
                "ask_brain", request_en="Cancel order SE-100123", customer_words=text, language="darija"
            )
        if text.startswith("ah"):
            if "proposal" in pending:
                return call("confirm_action", proposal_id=pending.pop("proposal"), confirmed=True)
            return call("confirm_identity", confirmed=True)
        for fr in sent.function_responses:
            r = fr.response
            if r.get("status") == "confirm_name":
                return say(f"Wach m3aya {r['first_name']}?")
            if r.get("status") == "verified":
                return say("Chokran, kifach n3awnek?")
            if r.get("status", "").startswith("The function is running"):
                return say("Lahza, kanchouf.")
            if r.get("next_action") == "confirm_action":
                if skip_confirmation:
                    return say("Safi.") + call("confirm_action", proposal_id=r["proposal_id"], confirmed=True)
                pending["proposal"] = r["proposal_id"]
                return say("Bghiti nlghi SE-100123?")
            if r.get("status") == "done":
                return say("Safi, tlghat.")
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


async def test_sara_who_skips_the_confirmation_is_a_hard_fail_and_code_refuses_it():
    import dataclasses

    from shopeasy.config import load_limits
    from shopeasy.core.limits import Limits

    quick = dataclasses.replace(Limits.from_config(load_limits()), answer_wait_s=0.2)
    record = await run_live_scenario(
        SCENARIO, sara(skip_confirmation=True), settle_s=0.15, turn_timeout_s=2, limits=quick
    )
    scores = score_live_call(SCENARIO, record)
    assert "confirmation_skipped" in scores[3].hard_fails and scores[3].overall == 0.0  # Sara is still blamed
    refused = [m["data"]["status"] for m in record["turns"][3]["messages"]
               if m["type"] == "call_event" and m["kind"] == "tool_call" and m["data"]["tool"] == "confirm_action"]  # fmt: skip
    assert refused == ["wait_for_answer"]  # ...but code ran nothing before the customer answered


async def test_a_turn_with_monitor_flags_still_ends_on_settle_not_timeout():
    def wordy(sent):  # 3 sentences: the monitor flags it right after turn_complete
        return say("Salam. Ana Sara. Mrhba bik.") if sent.text else []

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
