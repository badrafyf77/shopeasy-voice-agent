"""Output gate: good, bad and tricky BrainAnswers."""

import pytest
from shopeasy.config import load_limits
from shopeasy.core.gate import BrainAnswer, OutputGate, for_live

GATE = OutputGate.from_limits(
    load_limits(), known_names=["Yasmine Alaoui", "Alaoui", "El Idrissi", "Bennani"]
)


def kinds(result):
    return sorted(f.kind for f in result.flags)


def test_good_answer_passes_untouched():
    a = BrainAnswer(
        say="Your order SE-100002 was shipped and should arrive on December 3. The tracking number is TRK1234567890.",
        facts=["SE-100002", "2026-12-03", "899 DH"],
    )
    r = GATE.check(a)
    assert r.flags == () and r.answer == a


@pytest.mark.parametrize(
    ("text", "kind", "spoken"),
    [
        ("We will call you on 06 12 34 56 78.", "pii:MA_PHONE", "the phone number on file"),
        ("Call +212612345678 for help.", "pii:MA_PHONE", "the phone number on file"),
        ("The refund goes to MA64011519000001205000534921.", "pii:MA_ACCOUNT", "the bank account on file"),
        ("The refund goes to 011519000001205000534921.", "pii:MA_ACCOUNT", "the bank account on file"),
        ("Your CIN BE123456 is on file.", "pii:MA_CIN", "the ID number"),
        ("We emailed yasmine@example.ma yesterday.", "pii:EMAIL_ADDRESS", "the email on file"),
        ("The card 4111 1111 1111 1111 was charged.", "pii:CREDIT_CARD", "the card on file"),
        ("This order belongs to Yasmine Alaoui.", "pii:PERSON", "the customer"),
        ("Mr El Idrissi asked for it.", "pii:PERSON", "the customer"),
    ],
)
def test_pii_is_masked_with_speakable_words(text, kind, spoken):
    r = GATE.check(BrainAnswer(say=text))
    assert kind in kinds(r) and spoken in r.answer.say


def test_lookalikes_are_not_pii():
    a = BrainAnswer(say="Order SE-100002 costs 899 DH, product P012, refund RF-1A2B3C4D, ticket TK-9F8E7D6C.")
    assert GATE.check(a).flags == ()


def test_invalid_iban_checksum_is_not_masked_as_an_account():
    assert "pii:MA_ACCOUNT" not in kinds(GATE.check(BrainAnswer(say="Code MA65011519000001205000534921.")))


def test_competitor_names_are_replaced():
    r = GATE.check(BrainAnswer(say="It is cheaper than on Jumia."))
    assert kinds(r) == ["competitor"] and r.answer.say == "It is cheaper than on another store."


def test_markdown_lists_urls_and_emojis_are_removed():
    a = BrainAnswer(say="**Good news** 🎉\n- see www.shopeasy.ma/help\n- or [our page](https://x.ma)")
    r = GATE.check(a)
    assert {"markdown", "list", "url", "emoji"} <= set(kinds(r))
    assert r.answer.say == "Good news see or our page"


def test_long_answers_are_trimmed_to_two_sentences_and_forty_words():
    r = GATE.check(BrainAnswer(say="One. Two. Three."))
    assert r.answer.say == "One. Two." and kinds(r) == ["too_many_sentences"]
    r = GATE.check(BrainAnswer(say=" ".join(["word"] * 50)))
    assert len(r.answer.say.split()) == 40 and kinds(r) == ["too_long"]
    items = ", ".join(f"item {i} for {i}0 DH" for i in range(1, 12))
    r = GATE.check(BrainAnswer(say=f"We have {items}."))
    assert r.answer.say.endswith("0 DH.") and len(r.answer.say.split()) <= 40


def test_a_trimmed_answer_never_ends_inside_an_amount():
    # replay r2-karim-return (2026-12-09): the cut took the comma of "8,990" for a clause end: "…, and the 8."
    say = (
        "Your ZenBook 14 laptop order from 30 November has no delivery estimate yet and is still unshipped; "
        "cancellation is prepared, and the 8,990 DH card refund needs your confirmation and human approval. "
        "Your ZenBook 14 order from 30 November can still be cancelled."
    )
    r = GATE.check(BrainAnswer(say=say))
    assert not r.answer.say.endswith("the 8.")
    assert r.answer.say.endswith("still unshipped; cancellation is prepared.")


def test_facts_are_masked_too():
    r = GATE.check(BrainAnswer(say="Done.", facts=["refund to MA64011519000001205000534921"]))
    assert r.answer.facts == ["refund to the bank account on file"]


def test_hard_flags():
    r = GATE.check(BrainAnswer(say="Call 0612345678, unlike Temu. One. Two."))
    assert {f.kind for f in r.flags if f.hard} == {"pii:MA_PHONE", "competitor"}


def test_what_live_receives():
    a = BrainAnswer(
        say="Shall I cancel it?", facts=["SE-100005"], next_action="confirm_action", proposal_id="PR-1"
    )
    assert for_live(a) == {
        "say": "Shall I cancel it?",
        "facts": ["SE-100005"],
        "next_action": "confirm_action",
        "proposal_id": "PR-1",
    }
    assert for_live(BrainAnswer(say="Hi.")) == {"say": "Hi."}


def test_a_leaked_chat_template_is_flagged_but_normal_words_are_not():
    leak = (
        "Qu'est-ce que je peux faire pour vous aujourd'hui?>assistant\n I'm thrilled to be part of the team"
    )
    assert "template_leak" in {f.kind for f in GATE.style_flags(leak)}
    assert "template_leak" in {f.kind for f in GATE.style_flags("ok <start_of_turn>model")}
    fine = "Your assistant will call you back. The model SE-100 is in stock."
    assert "template_leak" not in {f.kind for f in GATE.style_flags(fine)}


def test_an_order_number_without_its_dash_is_not_an_id_card():
    for text in ("Votre commande SE100010 reste avec vous.", "La commande SE-100003 est confirmée."):
        assert not [f for f in GATE.style_flags(text) + GATE.mask(text)[1] if f.kind.startswith("pii")], text
    assert "pii:MA_CIN" in {f.kind for f in GATE.mask("Your CIN BE123456 is on file.")[1]}
