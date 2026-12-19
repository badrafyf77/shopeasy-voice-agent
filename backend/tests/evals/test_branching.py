from shopeasy.evals.branching import DATASET, Caller, assess, load_scripts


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
