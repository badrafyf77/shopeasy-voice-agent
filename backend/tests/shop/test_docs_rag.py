"""RAG on the help-center docs (LightRAG): built with a fake extraction LLM and the free hashing embedder."""

from shopeasy.shop.docs_rag import DOCS, DocsSearch, build, open_rag

DOCS_TEXT = [
    ("refunds.md", "Refund to a card. A card refund appears on the card account within 5 to 10 business days, "
                   "depending on the bank, once it is approved by a ShopEasy team member."),
    ("warranty.md", "Television repairs. After 30 days a broken television is repaired under the 12-month "
                    "manufacturer warranty; large items are diagnosed at home by the brand's technician."),
    ("delivery.md", "Delivery takes 2 to 4 business days in Casablanca and 3 to 6 business days elsewhere."),
]  # fmt: skip


def extractor(calls):
    """A fake LightRAG extraction LLM: one entity and one relation for the refund text, none for the rest."""

    async def llm(prompt, system_prompt=None, **_):
        calls.append(prompt)
        if "5 to 10 business days" not in f"{system_prompt}{prompt}" or "entity" not in f"{system_prompt}":
            return "<|COMPLETE|>"
        return ("entity<|#|>Card Refund<|#|>concept<|#|>A refund to a card appears within 5 to 10 business days.\n"
                "entity<|#|>ShopEasy Team<|#|>organization<|#|>Approves every refund.\n"
                "relation<|#|>ShopEasy Team<|#|>Card Refund<|#|>approval<|#|>A team member approves each card "
                "refund before it is paid.\n<|COMPLETE|>")  # fmt: skip

    return llm


async def searched(tmp_path, calls, topics, details):
    rag = await open_rag(tmp_path / "rag", "fake", extractor(calls))
    await build(rag, DOCS_TEXT)
    await rag.finalize_storages()
    built = len(calls)
    docs = DocsSearch(tmp_path / "rag", "fake")  # opens the saved index, as the MCP server does
    try:
        out = await docs.search("How long until my card refund arrives?", topics, details)
    finally:
        await docs.rag.finalize_storages()
    assert len(calls) == built  # the search itself asked no LLM
    return out


async def test_the_graph_finds_the_rule_and_its_passage_without_any_llm_call(tmp_path):
    calls = []
    out = await searched(tmp_path, calls, ["refund timing"], ["Card Refund"])
    assert len(calls) >= len(DOCS_TEXT)  # one extraction per chunk when building
    assert (
        out["passages"][0]["source"] == "refunds.md" and "5 to 10 business days" in out["passages"][0]["text"]
    )
    assert any("approves each card refund" in f for f in out["facts"])


async def test_with_no_graph_match_the_text_search_still_answers(tmp_path):
    """LightRAG returns nothing when no entity matches, even if the text search found the passage."""
    out = await searched(tmp_path, [], ["delivery speed"], ["parcel courier"])
    assert "refunds.md" in [p["source"] for p in out["passages"]]


async def test_without_an_index_the_search_says_so(tmp_path):
    import pytest
    from shopeasy.shop.service import ShopError

    with pytest.raises(ShopError, match="docs_unavailable"):
        await DocsSearch(tmp_path / "none", "fake").search("refund", [], [])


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
    from shopeasy.shop.docs_rag import corpus

    sections = dict(corpus())
    gift = sections["09-promotions-gift-cards-store-credit.md § 3. ShopEasy gift cards"]
    assert gift.startswith("# ShopEasy Promotions, Gift Cards and Store Credit") and "Promo codes" not in gift
    assert "\n## " not in "".join(t.split("\n## ", 1)[-1] for t in sections.values())  # one section per text
