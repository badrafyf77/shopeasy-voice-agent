"""Semantic search for the catalog, the FAQ and the help-center docs (`dspy.retrievers.Embeddings`, no infra).

Corpus vectors are computed once and cached on disk; the cache is rebuilt only when the corpus
or the embedding model changes. Query vectors are computed per search (one small embedding call
with a real model). `fake` = a free deterministic embedder for tests and offline dev.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

import dspy
import numpy as np

EMBED_DIMENSIONS = 512
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


class HashingEmbedder:
    """Free bag-of-words embedder: words + 4-letter prefixes hashed into a fixed vector."""

    def __init__(self, dim: int = EMBED_DIMENSIONS):
        self.dim = dim

    def __call__(self, texts: list[str] | str) -> np.ndarray:
        single = isinstance(texts, str)
        out = np.zeros((1 if single else len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate([texts] if single else texts):
            for word in re.findall(r"\w+", text.lower()):
                for feature in {word, word[:4]}:
                    h = int.from_bytes(hashlib.md5(feature.encode()).digest()[:4], "little")
                    out[row, h % self.dim] += 1.0
        return out[0] if single else out


def make_embedder(model: str, *, wait: bool = False):
    """`wait`: for indexing, sit out Gemini's per-minute limit. A live question fails at once instead."""
    if model == "fake":
        return HashingEmbedder()
    if model.startswith("gemini/"):
        # 100 texts is Gemini's batch limit
        return dspy.Embedder(_gemini(model.removeprefix("gemini/"), wait), batch_size=100, caching=False)
    return dspy.Embedder(model, dimensions=EMBED_DIMENSIONS)


def _gemini(name: str, wait: bool):
    """Gemini through its OpenAI-compatible endpoint. Not `dspy.Embedder(api_base=...)`: DSPy sorts the reply by
    `index`, which Gemini leaves empty (it answers in the order of the texts)."""
    from openai import OpenAI, RateLimitError

    client = OpenAI(api_key=os.environ["GOOGLE_API_KEY"], base_url=GEMINI_URL)

    def embed(texts: list[str]) -> list[list[float]]:
        for tries_left in reversed(range(10 if wait else 1)):
            try:
                reply = client.embeddings.create(
                    model=name, input=texts, dimensions=EMBED_DIMENSIONS, encoding_format="float"
                )
                break
            except RateLimitError as e:  # the free tier takes 100 texts a minute; a daily limit is final
                if not tries_left or "per minute" not in str(e):
                    raise
                time.sleep(60)
        if len(reply.data) != len(texts):
            raise RuntimeError(f"{name} returned {len(reply.data)} vectors for {len(texts)} texts")
        return [d.embedding for d in reply.data]

    return embed


class SemanticIndex:
    """Ranks a fixed list of (id, text) by similarity to a query."""

    def __init__(self, name: str, items: list[tuple[str, str]], embedder, model: str, cache_dir: Path | None,
                 corpus_embedder=None):  # fmt: skip
        self.ids = [i for i, _ in items]
        corpus = [t for _, t in items]
        path = Path(cache_dir) / f"{name}-{re.sub(r'[^\w.-]', '_', model)}" if cache_dir else None
        if path and self._cache_matches(path, corpus):
            self._retriever = dspy.retrievers.Embeddings.from_saved(str(path), embedder)
        else:
            self._retriever = dspy.retrievers.Embeddings(
                corpus=corpus, embedder=corpus_embedder or embedder, k=len(corpus)
            )
            self._retriever.embedder = embedder
            if path:
                self._retriever.save(str(path))

    @staticmethod
    def _cache_matches(path: Path, corpus: list[str]) -> bool:
        config = path / "config.json"
        return config.exists() and json.loads(config.read_text()).get("corpus") == corpus

    def rank(self, query: str) -> list[str]:
        return [self.ids[i] for i in self._retriever(query).indices]


def product_text(row) -> str:
    return f"{row['name']}. Category: {row['category']}. {row['description']}"


def faq_text(row) -> str:
    return f"{row['question_en']} {row['answer_en']} {row['question_fr']} {row['answer_fr']}"


def build_indexes(conn, model: str, cache_dir: Path | None) -> tuple[SemanticIndex, SemanticIndex]:
    """(products, faq). With a real model and no valid cache this makes paid embedding calls."""
    embedder, patient = make_embedder(model), make_embedder(model, wait=True)
    products = [(r["id"], product_text(r)) for r in conn.execute("SELECT * FROM products ORDER BY id")]
    faqs = [(r["id"], faq_text(r)) for r in conn.execute("SELECT * FROM faq ORDER BY id")]
    return (
        SemanticIndex("products", products, embedder, model, cache_dir, patient),
        SemanticIndex("faq", faqs, embedder, model, cache_dir, patient),
    )
