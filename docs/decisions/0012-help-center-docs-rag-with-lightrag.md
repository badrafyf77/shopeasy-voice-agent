# 0012: Help-center docs searched with LightRAG

- Status: **accepted** (Phase 13, 2026-12-09; your request: long enterprise docs and a well-known, non-naive RAG)
- Context: the FAQ is 25 short answers. G4 asked what happens to a TV that broke after two months: the FAQ only
  says "12-month warranty", and the brain added "contact the manufacturer", which is wrong.

## Decision
- 12 help-center documents in `docs/shop-docs/` (11,000 words: delivery, payments, returns, refunds,
  cancellations, warranty and repairs, account and security, privacy, promotions and gift cards, marketplace
  sellers, customer service, product guides), consistent with `shop/rules.py` (a test checks the key numbers).
- **LightRAG** (HKU, MIT): an LLM extracts entities and relations from each section once, offline
  (`uv run python -m shopeasy.shop.docs_rag --build`, 97 sections, 129 calls, $0.10); a search combines the
  knowledge graph with vector search ("mix"). Index in `data/search-cache/docs-rag-<embedding model>/`.
- No LLM at query time: the specialist's `search_docs(query, topics, details)` call gives LightRAG the
  keywords it would otherwise ask an LLM for. A search costs embeddings only (~1–1.6 s). Rerank is off.
- One section per chunk, led by its document's title (fixed 600-token chunks mixed sections: 7/10 test questions
  found the right passage in the top 4, now 8/10, and 10/10 in the top 8, which is what the tool returns).
- When no graph entity matches, LightRAG returns nothing even if the vector search found passages: code then
  asks for vector search only ("naive").
- `search_docs` is on mcp-readonly, for the FAQ specialist (after `search_faq`, when the FAQ does not answer
  every part of the question) and the returns specialist (change E).

## Measured
- `evals/datasets/docs_scenarios.yaml` (8 questions only the docs answer, en/fr/darija): 0.98, then 0.99 after
  the FAQ prompt fix ("FAQ answers are short…; never add a step they do not state"); no hard fails.

## Consequences
- The index is not in git (`data/` is ignored): build it once per machine; without it `search_docs` answers
  `docs_unavailable` and the specialist uses the FAQ.
- The docs and the code rules can drift: change both, then rebuild the index (~$0.10).
- On these 10 questions, vector search alone ranks the same as mix; the graph adds the `facts` lines. A reranker
  (LightRAG supports one) is the next step if retrieval misses on real calls.
