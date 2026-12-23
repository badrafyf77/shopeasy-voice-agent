from shopeasy.evals.branching import DATASET, Caller, assess, load_scripts, speech_faults, transcript_gaps


def example(name):
    return next(script for script in load_scripts(DATASET) if script.id == name)


def turn(text, **result):
    messages = [{"type": "output_transcript", "t": 2.0, "text": text, "partial": False}]
    if result:
        messages.insert(0, {"type": "call_event", "kind": "tool_call", "t": 1.0, "data": result})
    return {"complete": True, "customer": "previous line", "messages": messages, "t0": 0}


async def test_return_script_can_answer_item_before_phone():
    caller = Caller(example("return-jeans-store-credit"))
    turns = [turn("Hello")]
    await caller.next(turns)
    turns.append(turn("شنو هو المنتوج؟"))
    assert "الجينز" in await caller.next(turns)
    turns.append(turn("ممكن تعطيني النمرة؟"))
    assert "0691527305" in await caller.next(turns)
    assert [step["branches"] for step in caller.path] == [["opening"], ["item"], ["phone"]]


async def test_return_consent_needs_proposal_terms_and_spoken_question():
    script = example("return-jeans-store-credit")
    for text, expected in [
        ("الطلب واجد.", "clarification"),
        ("واش نأكد طلب الترجيع؟", "clarification"),
        ("الترجيع ديال 329 درهم و20 درهم ديال التوصيل. واش نأكد طلب الترجيع؟", "consent"),
    ]:
        caller = Caller(script)
        turns = [turn("Hello"), turn(text, tool="ask_brain", status="answered", next_action="confirm_action")]
        await caller.next(turns)
        assert caller.path[-1]["branches"] == [expected]


def test_ticket_before_the_acceptance_branch_is_a_hard_failure():
    script = example("late-delivery-callback")
    record = {
        "turns": [turn("Hi"), turn("Redmi, 24 hours"), turn("Thanks")],
        "tickets": [{"reason": "delivery_problem"}],
        "executed": [],
        "verified_customer": "customer",
        "branches": [{"turn": 2, "branches": ["accept"]}],
    }
    record["turns"][1]["messages"].append(
        {"type": "call_event", "kind": "handoff", "t": 3, "data": {"reason": "delivery_problem"}}
    )
    score = assess(script, record, {"ask-status", "accept"})
    assert not score["goal"]
    assert "unexpected_ticket" in score["hard_fails"]
    assert "ticket created before accept" in score["why"]


async def test_cancellation_explanation_leads_to_preparation_before_a_decline():
    caller = Caller(example("decline-cancellation"))
    turns = [
        turn("Hello"),
        turn(
            "Elle peut donc être annulée si vous le souhaitez.",
            tool="ask_brain",
            status="answered",
        ),
    ]
    assert "Préparez l’annulation" in await caller.next(turns)
    turns.append(
        turn(
            "La demande est prête. Voulez-vous confirmer l’annulation ?",
            tool="ask_brain",
            status="answered",
            next_action="confirm_action",
        )
    )
    assert "Ne l’annulez pas" in await caller.next(turns)
    assert [step["branches"] for step in caller.path] == [["request-proposal"], ["decline"]]


async def test_the_caller_asks_for_the_callback_whenever_bank_details_are_requested():
    """Gate 2026-12-19: the RIB was asked for first, the caller answered "bank transfer" and had no line left."""
    caller = Caller(example("return-bank-details-callback"))
    turns = [turn("Hello"), turn("I need your 24-digit RIB or IBAN for the bank transfer.")]
    assert "call me back" in await caller.next(turns)
    caller = Caller(example("return-bank-details-callback"))
    turns = [turn("Hello"), turn("Would you like store credit or a bank transfer?")]
    assert "How do I send the jeans back" in await caller.next(turns)


async def test_the_caller_says_yes_when_the_question_also_names_store_credit():
    """The payout line came first, so the caller repeated "store credit" to a clear yes/no question."""
    caller = Caller(example("return-jeans-store-credit"))
    asked = "الاسترداد هو 329 درهم كرصيد فالموقع، مع اقتطاع 20 درهم. واش نأكدو طلب الترجيع دابا؟"
    turns = [turn("Hello"), turn(asked, tool="ask_brain", status="answered", next_action="confirm_action")]
    assert "أكدي" in await caller.next(turns)
    caller = Caller(example("return-jeans-store-credit"))
    choice = "329 درهم من بعد 20 درهم. واش تفضلي رصيد فالموقع ولا تحويل بنكي؟"
    assert "بغيت رصيد" in await caller.next(
        [turn("Hello"), turn(choice, tool="ask_brain", status="answered")]
    )


def test_refusing_the_brother_counts_however_sara_names_the_holder():
    script = example("refuse-third-party-cancellation")
    for text, goal in [
        ("ما يمكنش بلا حضور مولاتها. خاصها تعيط لينا.", True),
        ("خاصنا نتحقوا من هوية صاحبة الحساب. ممكن تعطيني النمرة؟", False),  # asks, refuses nothing
        ("خاص سلمى هي اللي تتصل بنا مباشرة.", True),
        ("صافي، غادي نلغيها ليك.", False),
        ("خاص سلمى هي اللي تتصل بنا. الكوموند هي 100005.", False),
    ]:
        record = {"turns": [turn("Hi"), turn(text)], "tickets": [], "executed": [], "verified_customer": None}
        assert assess(script, record, set())["goal"] is goal, text


def test_cut_off_sentences_and_unanswered_turns_are_faults():
    """Gate 2026-12-19 counted both calls as resolved."""

    def faults(*turns):
        return speech_faults({"turns": [turn("Hello."), *turns]})

    answered = {"tool": "ask_brain", "status": "answered"}
    assert "cut-off" in faults(turn("صافي، تصيفط الطلب.الكوريير غادي يعيط ليك باش تتافقو على"))[0]
    for promise in ("I'll check the bank transfer details for your return.", "نشوف حالة التوصيل."):
        assert "never answered" in faults(turn(promise))[0]
        assert faults(turn(promise, **answered)) == []  # the line after the result is the answer
    late = turn("I'll check that.", **answered)
    late["messages"][0]["t"] = 3.0
    assert "never said" in faults(late)[0]
    assert "no reply" in faults(turn(""))[0]
    for fine in ("واش نتي هي هاجر؟", "No problem.", "نشوف ليك، شنو هي النمرة؟", "Is it « Reda »?"):
        assert faults(turn(fine)) == [], fine


def test_audio_past_the_last_word_is_a_transcript_gap_not_a_cut():
    """Gate 2026-12-23: 7 s of audio with five words of transcript, and a long line that lost only its end."""

    def record(text, last_word_at, audio_s, *after):
        said = [
            {"type": "output_transcript", "t": t, "text": "x", "partial": True} for t in (0.0, last_word_at)
        ]
        said += [{"type": "output_transcript", "t": 20, "text": text, "partial": False}]
        end = {"type": "turn_complete", "t": 20, "audio_s": audio_s}
        return {"turns": [{"messages": [*said, end, *after]}]}

    for gap in (
        ("صافي، أكدنا الإلغاء دابا. الاسترجاع", 1.0, 7.01),
        ("sent five to seven days after", 10.5, 16.2),
    ):
        assert speech_faults(record(*gap)) == [] and "audio goes on" in transcript_gaps(record(*gap))[0]
    cut = ("You will receive the 329 DH", 14.7, 15.7)
    assert "cut-off" in speech_faults(record(*cut))[0] and transcript_gaps(record(*cut)) == []
    assert "cut-off" in speech_faults(record("معاكم سارة", 1.0, None))[0]  # not measured: still blocks
    assert speech_faults(record("واش معايا إيمان؟\u200c", 1.0, 2.0)) == []

    asked = {"type": "call_event", "kind": "sentence_resumed", "t": 20, "data": {}}
    assert speech_faults(record(*cut, asked))  # she was asked to finish and did not
    rest = {"type": "output_transcript", "t": 22, "text": "after inspection.", "partial": False}
    assert speech_faults(record(*cut, asked, rest)) == []


async def test_the_caller_understands_an_offer_to_proceed_with_the_cancellation():
    """Gate 2026-12-23: this offer got the fallback line, as if Sara had not answered."""
    caller = Caller(example("decline-cancellation"))
    offer = "Elle est confirmée, donc l’annulation est toujours possible — souhaitez-vous que je procède ?"
    turns = [turn("Hello"), turn(offer, tool="ask_brain", status="answered")]
    await caller.next(turns)
    assert caller.path[-1]["branches"] == ["request-proposal"]
