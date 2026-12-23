from types import SimpleNamespace

import numpy as np
import pytest
from shopeasy.shop.db import connect
from shopeasy.shop.search import SemanticIndex, build_indexes, make_embedder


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


def test_gemini_vectors_keep_the_order_of_the_texts_without_an_index(monkeypatch):
    batches = []

    def create(*, input, **_):  # Gemini's OpenAI-compatible reply has no `index`; at most 100 texts a batch
        batches.append(len(input))
        return SimpleNamespace(data=[SimpleNamespace(index=None, embedding=[float(t), 1.0]) for t in input])

    monkeypatch.setenv("GOOGLE_API_KEY", "test")
    client = SimpleNamespace(embeddings=SimpleNamespace(create=create))
    monkeypatch.setattr("openai.OpenAI", lambda **_: client)
    embed = make_embedder("gemini/gemini-embedding-2")
    assert embed([str(i) for i in range(150)])[:, 0].tolist() == list(range(150))
    assert batches == [100, 50]
    assert np.array_equal(embed("7"), [7.0, 1.0])


def test_only_indexing_waits_for_the_minute_quota(monkeypatch):
    import httpx
    import openai

    waits, replies = [], []

    def create(*, input, **_):
        if replies:
            response = httpx.Response(429, request=httpx.Request("POST", "http://test"))
            raise openai.RateLimitError(replies.pop(), response=response, body=None)
        return SimpleNamespace(data=[SimpleNamespace(embedding=[1.0]) for _ in input])

    monkeypatch.setenv("GOOGLE_API_KEY", "test")
    monkeypatch.setattr("time.sleep", waits.append)
    client = SimpleNamespace(embeddings=SimpleNamespace(create=create))
    monkeypatch.setattr("openai.OpenAI", lambda **_: client)
    for wait, message in ((False, "requests per minute"), (True, "requests per day")):
        replies[:] = [message]
        with pytest.raises(openai.RateLimitError):
            make_embedder("gemini/m", wait=wait)(["a"])
    assert waits == []
    replies[:] = ["requests per minute"]
    assert make_embedder("gemini/m", wait=True)(["a"]).shape == (1, 1) and waits == [60]
