"""Search on the help-center docs, with the free hashing embedder."""

from shopeasy.shop.docs_rag import DOCS, corpus, docs_index


def test_a_question_finds_the_section_that_answers_it():
    top = docs_index("fake", None).rank("How do I return an item? How to start a return")[0]
    assert top == "03-returns.md § 5. How to start a return"


def test_the_shop_still_starts_when_the_docs_cannot_be_embedded(monkeypatch):
    def no_quota(texts):
        raise RuntimeError("quota exceeded")

    monkeypatch.setattr("shopeasy.shop.docs_rag.make_embedder", lambda *_, **__: no_quota)
    assert docs_index("gemini/x", None) is None


def test_the_shop_docs_are_long_and_say_what_the_shop_rules_say():
    """The help-center docs must not contradict the code's rules (shop/rules.py) or the FAQ."""
    from shopeasy.shop import rules

    docs = {p.name: p.read_text() for p in DOCS.glob("*.md")}
    assert len(docs) >= 12 and sum(len(t.split()) for t in docs.values()) > 10000
    returns = docs["03-returns.md"]
    for days in (rules.STANDARD_WINDOW_DAYS, rules.LONG_WINDOW_DAYS, rules.DEFECTIVE_WINDOW_DAYS):
        assert f"{days} days" in returns
    assert f"{rules.PICKUP_FEE_DH} DH" in returns
    assert "5 to 10 business days" in docs["04-refunds.md"] and "5 to 7 days" in docs["04-refunds.md"]

    # the FAQ and the docs agree on the points that once contradicted each other (2026-12-09 review)
    from shopeasy.shop.seed_data import FAQ, POLICIES

    faq = " ".join(f"{a} {b}" for _, _, _, a, _, b in FAQ) + " ".join(en + fr for _, _, en, fr in POLICIES)
    for wrong in (
        "not stored",
        "n'est pas conservé",
        "available instantly",
        "disponible immédiatement",
        "(instant)",
    ):
        assert wrong not in faq
    assert "not stored" not in " ".join(docs.values())  # real calls are recorded (decision 0009)
    assert "must be paid by card" in faq and "must be paid by card" in docs["02-payments.md"]
    assert [r[0] for r in FAQ] == [f"FAQ{i:02d}" for i in range(1, len(FAQ) + 1)]


def test_each_section_is_indexed_on_its_own_with_its_document_title():
    sections = dict(corpus())
    gift = sections["09-promotions-gift-cards-store-credit.md § 3. ShopEasy gift cards"]
    assert gift.startswith("# ShopEasy Promotions, Gift Cards and Store Credit") and "Promo codes" not in gift
    assert "\n## " not in "".join(t.split("\n## ", 1)[-1] for t in sections.values())  # one section per text
