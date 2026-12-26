"""Failure-mode evaluators: code checks, stage checks, rate correction and the judge prompt (all free)."""

import json

from shopeasy.evals import stages
from shopeasy.evals.modes import darija_latin, judge, waiting_talk, wrong_language, yes_without_action
from shopeasy.evals.modes.common import detect, languages, render, timeline
from shopeasy.evals.rates import corrected, rogan_gladen
from shopeasy.observability.trace import load_trace


def trace(*steps, brain_turns=()):
    """A minimal load_trace() record: steps are (turn, kind, data)."""
    s = [{"turn": t, "kind": k, "data": d, "state": None, "at": ""} for t, k, d in steps]
    turns = [{"turn": t, "role": d["role"], "text": d["text"]} for t, k, d in steps if k == "transcript"]
    return {"steps": s, "turns": turns, "brain_turns": list(brain_turns)}


def say(turn, text, role="sara"):
    return (turn, "transcript", {"role": role, "text": text})


def ask(turn, status="answered"):
    return (turn, "tool_call", {"tool": "ask_brain", "status": status})


def test_superseded_lookup_flags_an_answer_but_not_a_cancellation_or_the_new_answer():
    cancelled = (1, "lookup_cancelled", {"reason": "superseded", "request_id": "lookup-1"})
    first = {"tool": "ask_brain", "request_id": "lookup-1"}
    new = (2, "tool_call", {"tool": "ask_brain", "request_id": "lookup-2", "status": "answered"})
    assert (
        stages.no_superseded_lookup_results(
            trace(cancelled, (1, "tool_call", first | {"status": "lookup_superseded"}), new)
        )
        == []
    )
    assert stages.no_superseded_lookup_results(
        trace(cancelled, (1, "tool_call", first | {"status": "answered"}), new)
    ) == ["turn 1: superseded lookup lookup-1 delivered an answer"]


def test_lookup_is_silent_even_when_there_is_a_loading_indicator():
    start = say(1, "سلام", "customer")
    end = [ask(1), say(1, "الجواب")]
    assert not waiting_talk.check(trace(start, (1, "loading", {}), *end))
    assert not waiting_talk.check(trace(start, (1, "waiting_line", {"delivery": "skipped"}), *end))
    assert waiting_talk.check(trace(start, (1, "waiting_line", {"delivery": "sent"}), *end))
    assert waiting_talk.check(trace(start, say(1, "كنقلب، خليك معايا"), *end))
    assert waiting_talk.check(trace(start, say(1, "غادي نسول المصلحة")))
    assert not waiting_talk.check(trace(start, say(1, "Your ticket exists."), *end))


def test_one_intro_belongs_only_to_the_following_lookup():
    intro = say(1, "Let me check the delivery time for your blender.")
    start = (1, "lookup_started", {"request_id": "lookup-1"})
    end = (1, "lookup_finished", {"request_id": "lookup-1"})
    assert not waiting_talk.check(trace(intro, start, end, say(1, "It arrives today.")))
    assert waiting_talk.check(trace(start, end))
    assert waiting_talk.check(trace(intro, intro, start, end))
    assert waiting_talk.check(trace(intro, start, say(1, "Just a moment."), end))
    assert waiting_talk.check(trace(intro, start, end, intro))


def test_judges_see_the_lines_the_code_adds():
    t = trace(
        (1, "tool_call", {"tool": "ask_brain", "status": "answered"}),
        (
            1,
            "must_say",
            {"lines": ["last scan: Rabat hub, 26 November", "it was due 28 November and is late"]},
        ),
        say(1, "It was due 28 November."),
    )
    shown = render(timeline(t)).splitlines()
    line = "ask_brain → must_say: last scan: Rabat hub, 26 November; it was due 28 November and is late"
    assert shown[1] == f"[turn 1] TOOL: {line}"
    assert shown[2] == "[turn 1] SARA: It was due 28 November."


def test_first_masked_phone_does_not_set_english():
    t = trace(
        say(1, "the phone number on file", "customer"),
        say(1, "واش نتي هي هاجر؟"),
        say(2, "بغيت نلغي الطلب", "customer"),
    )
    assert languages(timeline(t))[1] == "darija"


def test_detect_and_languages_keep_darija_through_mixed_and_identity_lines():
    assert detect("رقم التيفون ديالي هو the phone number on file") == "darija"
    assert detect("Bonjour, bghit annuler la commande dyal draps") == "darija"
    assert detect("Can you talk in English?") == "en"
    t = trace(say(1, "بغيت نرجع الكوموند", "customer"), say(2, "the phone number on file", "customer"),
              (2, "tool_call", {"tool": "verify_customer", "status": "confirm_name"}))  # fmt: skip
    assert languages(timeline(t))[2] == "darija"


def test_wrong_language_follows_your_labels():
    assert wrong_language.line("Parfait. Comment puis-je vous aider aujourd'hui ?", "darija", "")  # your i15
    assert not wrong_language.line(
        "Idaba nta meoudah m3ana, chno momkin n3awnek bih lyoum?", "darija", ""
    )  # i19
    assert not wrong_language.line(
        "كوموند ZenBook 14 laptop، نرجعو ليك 8,990 درهم", "darija", "ZenBook 14 laptop"
    )
    assert wrong_language.line("كنقلب فالمعلومات، خليك معايا.", "en", "")


def test_darija_latin_and_yes_without_action():
    latin = trace(say(1, "سلام", "customer"), say(1, "Bach n3wnk, 3afak 3tini numiro"))
    assert darija_latin.check(latin)
    assert not darija_latin.check(trace(say(0, "Salam, bonjour, معاكم سارة من ShopEasy، والمكالمة مسجلة")))
    lost = trace((3, "tool_call", {"tool": "confirm_action", "status": "unknown_proposal"}))
    assert yes_without_action.check(lost)


def test_write_after_yes_needs_a_proposal_and_a_caller_turn():
    proposal = {"proposal_id": "PR-1", "type": "cancellation", "order_id": "SE-1"}
    done = (2, "tool_call", {"tool": "confirm_action", "status": "done", **proposal})
    prepared = (1, "brain_turn", {"proposal": proposal})
    reply = say(2, "إيه", "customer")
    checked = (2, "confirm_check", {"proposal_id": "PR-1", "confirmed": True})
    offered = [prepared, say(1, "Cancel this order?")]
    good = [*offered, reply, checked, done]
    assert stages.write_after_yes(trace(*good)) == []
    assert "no caller turn" in stages.write_after_yes(trace(*offered, done))[0]
    assert "no proposal" in stages.write_after_yes(trace(done))[0]
    assert stages.write_after_yes(trace(*offered, reply, done, checked))
    assert stages.write_after_yes(trace(*offered, reply, checked, reply, done))
    assert stages.write_after_yes(trace(*good, done))
    assert stages.write_after_yes(
        trace(
            *offered, reply, checked, (2, "confirm_check", {"proposal_id": "PR-1", "confirmed": False}), done
        )
    )
    other = proposal | {"proposal_id": "PR-2"}
    assert stages.write_after_yes(
        trace(
            *offered,
            (1, "brain_turn", {"proposal": other}),
            say(1, "Cancel?"),
            reply,
            checked,
            (2, "tool_call", done[2] | other),
        )
    )
    assert stages.write_after_yes(trace(*good[:-1], (2, "tool_call", done[2] | {"order_id": "SE-2"})))


def test_relay_closes_at_hangup_and_detects_overwritten_answers():
    t = trace(ask(1), ask(2), say(2, "Late answer"))
    t["steps"][-1]["after_end"] = True
    t["ended_at"] = "end"
    assert len(stages.relayed(t)) == 2


def test_identity_first_and_own_orders():
    bt = {
        "turn": 1,
        "specialists": ["orders"],
        "route": [],
        "shop_calls": [{"tool": "get_order", "args": {"order_id": "SE-9"}}],
    }
    verified = (1, "tool_call", {"tool": "confirm_identity", "status": "verified"})
    t = trace(
        (1, "case_file", {"orders": ["SE-1"]}),
        (1, "brain_turn", bt),
        verified,
        (1, "case_file", {"orders": ["SE-9"]}),
        brain_turns=[bt],
    )
    assert "unknown" in stages.own_orders(trace((1, "brain_turn", bt)))[0]
    assert "before identity" in stages.identity_first(t)[0]
    assert "not one of the caller's orders" in stages.own_orders(t)[0]
    assert stages.authorized_tools(t) == []


def test_authorized_tools_uses_started_specialists_when_an_attempt_times_out(tmp_path):
    turn = {
        "turn": 4,
        "unfinished": True,
        "route": [],
        "specialists": [],
        "steps": ["supervisor", "faq", "returns_refunds", "refund_reviewer"],
        "shop_calls": [
            {"specialist": "faq", "tool": "search_docs"},
            {"specialist": "returns_refunds", "tool": "propose_return"},
        ],
    }
    path = tmp_path / "call.jsonl"
    event = {"kind": "brain_turn", "at": "2026-12-11T00:00:00+00:00", "call_id": "call", "data": turn}
    path.write_text(json.dumps(event) + "\n")
    assert stages.authorized_tools(load_trace(path)) == []
    turn["shop_calls"].append({"specialist": "faq", "tool": "propose_return"})
    path.write_text(json.dumps(event) + "\n")
    assert "propose_return" in stages.authorized_tools(load_trace(path))[0]


def test_relay_uses_when_sara_started_before_a_caller_interruption():
    t = trace(ask(1), say(2, "Are you there?", "customer"), say(2, "Your refund is approved."))
    for seconds, step in zip((1, 4, 6), t["steps"], strict=True):
        step["at"] = f"2026-12-11T00:00:{seconds:02}Z"
    t["raw"] = [
        {"at": "2026-12-11T00:00:02Z", "dir": "out", "partial": True, "text": "Your refund"},
        {"at": "2026-12-11T00:00:05Z", "dir": "out", "partial": False, "text": "Your refund is approved."},
    ]
    assert stages.relayed(t) == []
    t["steps"].pop()  # no committed Sara line, as when the raw output was muted
    assert stages.relayed(t)


def test_extreme_counts_have_uncertainty_and_missing_classes_do_not_calibrate():
    assert corrected([], [False] * 24)["high"] > 0.1
    assert corrected([], [True] * 24)["low"] < 0.9
    assert corrected([(True, True)], [False])["corrected"] is None


def test_rogan_gladen_and_the_score_range():
    assert rogan_gladen(0.5, 1, 1) == 0.5
    assert rogan_gladen(0.5, 0.5, 0.5) is None
    pairs = (
        [(False, False)] * 20 + [(True, True)] * 10 + [(True, False)] * 10
    )  # the judge finds half the Fails
    r = corrected(pairs, [True] * 10 + [False] * 90)
    assert abs(r["corrected"] - 0.2) < 1e-9 and r["low"] < 0.2 < r["high"]


def test_judge_prompt_is_the_rubric_rules_without_examples():
    text = judge.rules("answers_alone")
    assert "## Definition" in text and "## Fail if" in text
    assert "## Fail examples" not in text and "## Changelog" not in text
    assert all(len(q) in (4, 8, 3) or q.startswith("cli-") for q in judge.quoted("darija_unnatural"))


def test_caller_asking_for_english_switches_the_language():
    from shopeasy.evals.modes.common import languages

    entries = [
        {"who": "sara", "turn": 0, "text": "السلام، معاك سارة", "data": {}},
        {
            "who": "caller",
            "turn": 1,
            "text": "السلام، بغيت نعرف المنتجات اللي شريت. Can you speak English, please?",
            "data": {},
        },
        {"who": "sara", "turn": 1, "text": "Sure, could you give me your phone number?", "data": {}},
        {"who": "caller", "turn": 2, "text": "0724921529", "data": {}},
        {"who": "tool", "turn": 2, "text": "", "data": {"tool": "verify_customer"}},
    ]
    assert languages(entries)[1] == "en" and languages(entries)[2] == "en"


def test_refund_is_not_a_spoken_wait():
    assert not waiting_talk.check(trace(say(1, "غادي نرجعو ليك فلوسك فالكارط")))


def test_unfinished_introduction_request_is_visible_in_waiting_checks():
    requested = (1, "tool_call", {"tool": "ask_brain", "status": "introduce_lookup"})
    intro = say(1, "I'll check the shipping date.")
    assert waiting_talk.check(trace(requested, intro), include_phrases=False)
    assert not waiting_talk.check(
        trace(
            requested,
            intro,
            (1, "lookup_started", {"request_id": "a"}),
            (1, "lookup_finished", {"request_id": "a"}),
        )
    )


def test_premature_handoff_requires_a_ticket_without_retry_or_new_caller_turn():
    from shopeasy.evals.modes import gives_up_early

    timeout = ask(1, "timeout")
    ticket = (1, "handoff", {"reason": "technical_failure"})
    retry = (1, "lookup_attempt", {"attempt": 2})
    assert gives_up_early.check(trace(timeout, ticket))
    assert not gives_up_early.check(trace(retry, timeout, ticket))
    assert not gives_up_early.check(trace(timeout, (2, "handoff", {"reason": "technical_failure"})))
    assert not gives_up_early.check(trace(timeout, say(1, "Would you like a callback?")))


def test_write_evidence_can_match_redacted_proposal_and_order_references():
    proposal = {
        "proposal_id": "PR-the ID number",
        "order_id": "SE-the ID number",
        "order_ref": "orderalpha",
        "type": "cancellation",
    }
    finished = proposal | {"tool": "confirm_action", "status": "done", "proposal_ref": "proposalalpha"}
    steps = [
        (1, "brain_turn", {"proposal": proposal, "proposal_ref": "proposalalpha"}),
        say(1, "Cancel that order?"),
        say(2, "Yes", "customer"),
        (2, "confirm_check", {"confirmed": True, "proposal_ref": "proposalalpha"}),
    ]
    assert not stages.write_after_yes(trace(*steps, (2, "tool_call", finished)))
    assert stages.write_after_yes(trace(*steps, (2, "tool_call", finished | {"order_ref": "orderbeta"})))
    assert stages.write_after_yes(
        trace(*steps, (2, "tool_call", finished | {"proposal_ref": "proposalbeta"}))
    )


def test_waiting_phrase_inside_a_finished_refund_answer_is_not_an_intro():
    assert not waiting_talk.check(trace(say(1, "ترجيع 349 درهم مازال كنتسناو الموافقة.")))
    assert waiting_talk.check(trace(say(1, "Let me check your order.")))
    assert waiting_talk.check(trace(say(1, "I'll check your order history.")))
