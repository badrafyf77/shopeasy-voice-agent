"""Identity state machine (decision 0003): phone → name read back → customer confirms → verified."""

import pytest
from shopeasy.core.identity import (
    Identity,
    identity_affirmed,
    normalize_phone,
    on_confirmation,
    on_phone,
    only_affirms_identity,
)

FOUND = ("C001", "Yasmine")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0612345678", "0612345678"),
        ("06 12 34 56 78", "0612345678"),
        ("06-12-34-56-78", "0612345678"),
        ("+212 6 12 34 56 78", "0612345678"),
        ("00212712345678", "0712345678"),
        ("212612345678", "0612345678"),
        ("0512345678", "0512345678"),
        ("061234567", None),
        ("0812345678", None),
        ("phone", None),
        ("", None),
    ],
)
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


def test_happy_path():
    s, out = on_phone(Identity(), "06 12 34 56 78", FOUND)
    assert out == {"status": "confirm_name", "first_name": "Yasmine"}
    assert s.status == "awaiting_confirmation" and s.customer_id is None
    s, out = on_confirmation(s, True)
    assert out == {"status": "verified", "first_name": "Yasmine"}
    assert (s.status, s.customer_id, s.first_name, s.failures) == ("verified", "C001", "Yasmine", 0)


def test_unknown_phone_counts_as_a_failure():
    s, out = on_phone(Identity(), "0699999999", None)
    assert out == {"status": "not_found", "attempts_left": 2}
    assert (s.status, s.failures) == ("anonymous", 1)


def test_malformed_phone_does_not_count():
    s, out = on_phone(Identity(), "06 12", FOUND)
    assert out == {"status": "invalid_phone"} and s.failures == 0


def test_customer_says_no_to_the_name():
    s, _ = on_phone(Identity(), "0612345678", FOUND)
    s, out = on_confirmation(s, False)
    assert out == {"status": "not_confirmed", "attempts_left": 2}
    assert (s.status, s.failures, s.candidate_id) == ("anonymous", 1, None)


def test_three_failures_end_in_a_handoff_and_stay_there():
    s = Identity()
    s, _ = on_phone(s, "0699999999", None)
    s, _ = on_phone(s, "0612345678", FOUND)
    s, _ = on_confirmation(s, False)
    s, out = on_phone(s, "0699999998", None)
    assert out == {"status": "handoff", "reason": "identity_failed"} and s.status == "failed"
    assert on_phone(s, "0612345678", FOUND)[1] == {"status": "handoff", "reason": "identity_failed"}
    assert on_confirmation(s, True)[1] == {"status": "handoff", "reason": "identity_failed"}


def test_confirmation_without_a_pending_check():
    assert on_confirmation(Identity(), True)[1] == {"status": "no_pending_check"}


def test_verified_caller_cannot_switch_identity_mid_call():
    s, _ = on_phone(Identity(), "0612345678", FOUND)
    s, _ = on_confirmation(s, True)
    s2, out = on_phone(s, "0711111111", ("C002", "Karim"))
    assert out == {"status": "already_verified", "first_name": "Yasmine"} and s2 == s


def test_new_phone_while_awaiting_confirmation_replaces_the_candidate():
    s, _ = on_phone(Identity(), "0612345678", FOUND)
    s, out = on_phone(s, "0711111111", ("C002", "Karim"))
    assert out["first_name"] == "Karim" and s.candidate_id == "C002"


def test_failure_limit_is_configurable():
    s, out = on_phone(Identity(), "0699999999", None, max_failures=1)
    assert out["status"] == "handoff"


def test_spoken_identity_question_ignores_diacritics_but_requires_the_correct_name():
    from shopeasy.core.identity import is_identity_question

    assert is_identity_question("واش معاك هَاجَر؟", "Hajar")
    assert not is_identity_question("واش معاك حجر؟", "Hajar")


@pytest.mark.parametrize("reply, only", [
    ("Yes", True), ("Yes, I'm Karim.", True), ("Oui, je suis Karim.", True), ("إيه، أنا كريم.", True), ("iyeh", True),
    ("إيه، أنا كريم. وفوقاش غادي يرجعو الفلوس؟", False), ("Oui, mais annulez tout", False), ("No", False),
    ("Yes, I'm Omar", False), ("", False),
])  # fmt: skip
def test_a_reply_that_only_confirms_the_name(reply, only):
    assert only_affirms_identity(reply, "Karim") is only


@pytest.mark.parametrize(
    "reply",
    [
        "Oui, c'est moi.",
        "Oui, c’est bien moi.",
        "Oui, je suis bien Hicham.",
        "Oui, c'est moi, Hicham.",
        "Oui, c'est moi. Où sont mes commandes ?",
        "Yes, this is me.",
        "Yes, this is he.",
    ],
)
def test_a_yes_followed_by_its_me_confirms_the_name(reply):
    """Call cli-1805: "Oui, c'est moi." was refused because "moi" was read as another name."""
    assert identity_affirmed(reply, "Hicham")


@pytest.mark.parametrize(
    "reply",
    [
        "Oui, c'est moi, Karim.",
        "Oui, c'est moi, son frère.",
        "Oui, c'est moi. Je suis Karim.",
        "Oui, c'est Karim.",
        "Yes, I'm her brother.",
        "Yes, this is her husband.",
        "Non, c'est pas moi.",
    ],
)
def test_its_me_never_hides_another_person(reply):
    assert not identity_affirmed(reply, "Hicham")


def test_its_me_alone_keeps_the_saved_request():
    assert only_affirms_identity("Oui, c'est moi.", "Hicham")
    assert not only_affirms_identity("Oui, c'est moi. Où sont mes commandes ?", "Hicham")
