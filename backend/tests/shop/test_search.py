from shopeasy.shop.db import connect
from shopeasy.shop.search import SemanticIndex, build_indexes


def test_fake_embedder_finds_the_obvious_matches(shop_db):
    conn = connect(shop_db)
    products, faq = build_indexes(conn, "fake", None)
    top = lambda idx, q: idx.rank(q)[0]  # noqa: E731
    name = lambda pid: conn.execute("SELECT name FROM products WHERE id = ?", (pid,)).fetchone()[0]  # noqa: E731
    assert name(top(products, "running shoes")) == "Running shoes AirRun"
    assert "tajine" in name(top(products, "a tajine for cooking")).lower()
    assert top(faq, "how much is delivery, does it cost anything") == "FAQ02"
    assert top(faq, "combien de jours pour retourner un article") == "FAQ09"


def test_corpus_vectors_are_cached_and_rebuilt_when_the_corpus_changes(tmp_path):
    calls = []

    def embedder(texts):
        calls.append(len(texts) if isinstance(texts, list) else 1)
        from shopeasy.shop.search import HashingEmbedder

        return HashingEmbedder()(texts)

    items = [("a", "red shoes"), ("b", "blue kettle")]
    SemanticIndex("t", items, embedder, "m", tmp_path)
    SemanticIndex("t", items, embedder, "m", tmp_path)  # cache hit: no corpus embedding
    assert calls == [2]
    idx = SemanticIndex("t", [*items, ("c", "green lamp")], embedder, "m", tmp_path)
    assert calls == [2, 3]
    assert idx.rank("kettle")[0] == "b"
