"""RAG on ShopEasy's help-center documents (docs/shop-docs) with LightRAG (HKU, MIT): a knowledge graph of the
shop's entities and rules plus vector search over the text, queried together ("mix" mode).

Built once, offline, by an LLM that reads every chunk and extracts entities and relations (paid, ~1 call per
chunk): `uv run python -m shopeasy.shop.docs_rag --build`. At query time there is no LLM call: the specialist's
own tool call gives LightRAG the keywords it would otherwise ask an LLM for, so a search costs only embeddings
(the query, the topics and the details), and the specialist reads the retrieved text and facts itself.
The FAQ keeps its own search (search_faq); the docs repeat the policies at length, so they are not indexed twice.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import logging
import time
from pathlib import Path

import dspy
import numpy as np
from lightrag import LightRAG, QueryParam
from lightrag.kg.shared_storage import initialize_pipeline_status
from lightrag.utils import EmbeddingFunc

from shopeasy.config.settings import REPO_ROOT
from shopeasy.shop.search import EMBED_DIMENSIONS, make_embedder
from shopeasy.shop.service import ShopError

log = logging.getLogger(__name__)
DOCS = REPO_ROOT / "docs" / "shop-docs"
TOP_CHUNKS, TOP_FACTS, CHUNK_CHARS = 8, 8, 1500


class Complete(dspy.Signature):
    """Follow the instructions exactly and reply with only the output they ask for, in their format."""

    system: str = dspy.InputField()
    prompt: str = dspy.InputField()
    output: str = dspy.OutputField()


def dspy_llm(lm: dspy.LM):
    """LightRAG's LLM hook on a DSPy LM (cost tracked in lm.history like every other call of the project)."""
    complete = dspy.Predict(Complete)
    complete.set_lm(lm)

    async def llm(prompt: str, system_prompt: str | None = None, history_messages=None, **_) -> str:
        history = "\n".join(f"{m['role']}: {m['content']}" for m in history_messages or [])
        with dspy.context(
            adapter=dspy.JSONAdapter()
        ):  # the default format failed to parse, costing a 2nd call
            out = await complete.acall(system=system_prompt or "", prompt=f"{history}\n{prompt}".strip())
        return out.output

    return llm


def embedding(model: str) -> EmbeddingFunc:
    embed = make_embedder(model)

    async def func(texts: list[str]) -> np.ndarray:
        return np.asarray(await asyncio.to_thread(embed, list(texts)), dtype=np.float32)

    return EmbeddingFunc(embedding_dim=EMBED_DIMENSIONS, func=func)


async def open_rag(working_dir: Path, embedding_model: str, llm=None) -> LightRAG:
    """`llm` is needed only to build; searching never calls it (keywords come with the query)."""

    async def no_llm(*_, **__) -> str:
        raise RuntimeError("the docs index calls no LLM at query time: pass topics and details")

    working_dir.mkdir(parents=True, exist_ok=True)
    rag = LightRAG(
        working_dir=str(working_dir),
        # LightRAG keeps its stores in process-wide memory by workspace name: one name per index, or two
        # indexes opened in one process (tests, evals) read each other's data
        workspace=hashlib.md5(str(working_dir.resolve()).encode()).hexdigest()[:12],
        llm_model_func=llm or no_llm,
        embedding_func=embedding(embedding_model),
        chunk_token_size=600,  # policy text is dense: small chunks keep one rule per hit
        chunk_overlap_token_size=80,
        entity_extract_max_gleaning=0,  # one extraction pass per chunk (cost); the docs are short and plain
        llm_model_max_async=4,
        enable_llm_cache=True,
    )
    await rag.initialize_storages()
    await initialize_pipeline_status()
    return rag


def corpus() -> list[tuple[str, str]]:
    """(source, text) of every section of every help-center document, each led by its document's title.
    Fixed 600-token chunks mixed 2-3 sections and buried rules (the gift-card refund rule inside a promo-code
    chunk): one section per chunk keeps one topic per hit. LightRAG still splits a section over 600 tokens."""
    items = []
    for path in sorted(DOCS.glob("*.md")):
        title, *sections = path.read_text().split("\n## ")
        items.append((path.name, title))
        for section in sections:
            heading = section.split("\n", 1)[0].strip()
            items.append((f"{path.name} § {heading}", f"{title.splitlines()[0]}\n\n## {section}"))
    return items


async def build(rag: LightRAG, items: list[tuple[str, str]]) -> None:
    await rag.ainsert([t for _, t in items], ids=[s for s, _ in items], file_paths=[s for s, _ in items])


class DocsSearch:
    """What `search_docs` on the readonly MCP server calls. The index opens on the first search (LightRAG's
    storages are async); with no index built, the search says so instead of answering from nothing."""

    def __init__(self, working_dir: Path, embedding_model: str, rag: LightRAG | None = None):
        self.working_dir, self.embedding_model, self.rag = Path(working_dir), embedding_model, rag
        self._lock = asyncio.Lock()

    async def _open(self) -> LightRAG:
        async with self._lock:
            if self.rag is None:
                if not any(self.working_dir.glob("*/kv_store_doc_status.json")):
                    raise ShopError(
                        "docs_unavailable", "the help-center docs are not indexed; use search_faq"
                    )
                self.rag = await open_rag(self.working_dir, self.embedding_model)
        return self.rag

    async def search(self, query: str, topics: list[str], details: list[str]) -> dict:
        if not query.strip() or len(query) > 500:
            raise ShopError("bad_query", "give the customer's question, under 500 characters")
        rag, started = await self._open(), time.perf_counter()
        topics, details = (
            topics[:5] or [query],
            details[:8] or [query],
        )  # never empty: LightRAG would ask an LLM
        data = await self._query(rag, query, "mix", topics, details)
        if not data.get("chunks"):
            # LightRAG returns nothing when no graph entity matches, even if the text search found passages
            data = await self._query(rag, query, "naive", topics, details)
        chunks = [{"source": c.get("file_path"), "text": c.get("content", "")[:CHUNK_CHARS]}
                  for c in (data.get("chunks") or [])[:TOP_CHUNKS]]  # fmt: skip
        facts = [
            r["description"] for r in (data.get("relationships") or [])[:TOP_FACTS] if r.get("description")
        ]
        facts += [
            e["description"] for e in (data.get("entities") or [])[: TOP_FACTS // 2] if e.get("description")
        ]
        return {"passages": chunks, "facts": facts, "ms": round((time.perf_counter() - started) * 1000)}

    @staticmethod
    async def _query(rag: LightRAG, query: str, mode: str, topics: list[str], details: list[str]) -> dict:
        param = QueryParam(mode=mode, hl_keywords=topics, ll_keywords=details, top_k=20, chunk_top_k=TOP_CHUNKS,
                           enable_rerank=False)  # fmt: skip
        return (await rag.aquery_data(query, param)).get("data") or {}


def index_dir(cache_dir: Path, embedding_model: str) -> Path:
    return Path(cache_dir) / f"docs-rag-{embedding_model.replace('/', '_')}"


async def _build_main() -> None:
    from shopeasy.brain.lm import make_lm
    from shopeasy.config import load_settings

    settings = load_settings()
    lm = make_lm(settings.brain_model, settings.openai_api_key, serving=False, reasoning_effort="low")
    path = index_dir(settings.search_cache_dir, settings.embedding_model)
    rag = await open_rag(path, settings.embedding_model, dspy_llm(lm))
    items, started = corpus(), time.perf_counter()
    await build(rag, items)
    await rag.finalize_storages()
    cost = sum(h.get("cost") or 0 for h in lm.history)
    print(f"{path}: {len(items)} sections in {time.perf_counter() - started:.0f} s, {len(lm.history)} LLM calls, "
          f"${cost:.4f}")  # fmt: skip


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--build", action="store_true", help="index docs/shop-docs (paid: one LLM call per chunk)")
    if p.parse_args().build:
        asyncio.run(_build_main())


if __name__ == "__main__":
    main()
