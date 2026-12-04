from shopeasy.config import load_limits
from shopeasy.core.gate import OutputGate
from shopeasy.core.monitor import TranscriptMonitor

GATE = OutputGate.from_limits(load_limits(), known_names=["Alaoui"])


def kinds(flags):
    return [f.kind for f in flags]


def test_pii_is_flagged_once_as_soon_as_it_is_complete():
    m = TranscriptMonitor(GATE)
    assert m.feed("Rah ghadi n3ayto lik f ") == []
    assert m.feed("06 12 34") == []  # not a full number yet
    assert kinds(m.feed(" 56 78, ")) == ["pii:MA_PHONE"]
    assert m.feed("inchallah.") == []  # already reported this turn


def test_competitor_and_length_rules():
    m = TranscriptMonitor(GATE)
    assert kinds(m.feed("C'est moins cher que sur Jumia. ")) == ["competitor"]
    m.feed("Deux. Trois.")
    assert kinds(m.end_turn()) == ["too_many_sentences"]


def test_each_turn_starts_clean():
    m = TranscriptMonitor(GATE)
    assert kinds(m.feed("Madame Alaoui")) == ["pii:PERSON"]
    assert m.end_turn() == []  # reported during the turn already
    assert kinds(m.feed("Madame Alaoui")) == ["pii:PERSON"]  # new turn: reported again


def test_normal_turn_has_no_flags():
    m = TranscriptMonitor(GATE)
    m.feed("Salam, ana Sara men ShopEasy. ")
    m.feed("Kifach n9der n3awnek?")
    assert m.end_turn() == []


def test_length_flags_are_soft():
    m = TranscriptMonitor(GATE)
    m.feed("Salam! Ana Sara men ShopEasy. Kifach n9der n3awnek?")
    assert [f.hard for f in m.end_turn()] == [False]
