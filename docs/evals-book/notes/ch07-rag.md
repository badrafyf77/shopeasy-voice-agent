# Ch 7 — Evaluating RAG (notes)

Source: `docs/evals-book/chapters/ch07.md`. Figures: 7-1 two-stage retrieval, 7-2 synthetic QA generation, 7-3 DCG discount, 7-4 chunk overlap. ShopEasy relevance: FAQ + catalog search (`search_faq`, `search_products`, embeddings in mcp-readonly); agentic RAG (specialists call search tools themselves).

## Overview
- Each stage (query construction, retrieval, rerank, generation) has its own failure modes, and they're interdependent (bad retrieval → no correct answer possible).
- Consumer is an LLM → **recall** matters most at stage 1; but not unlimited (context, cost, noise).
- Two-stage: **Stage 1** broad, cheap, high recall (ANN embeddings / BM25); **Stage 2** rerank, precision (cross-encoder or LLM-as-reranker).
- **Agentic RAG** (model writes/reformulates its own queries) adds questions: retrieved at the right time? good query? → ch8.
- Since 2023: hybrid BM25 + dense with RRF = default; ColBERT late interaction; long context hasn't killed RAG (attribution, cost, focus).
- **Evaluate retrieval alone first**: if the right doc isn't surfaced, no generation work helps.

## Building a retrieval eval set
- Best: hand-curated realistic questions mapped to the exact chunk(s). Expensive.
- Synthetic (Fig 7-2): per chunk, LLM extracts a **self-contained fact** + writes a question answered by it → (question, answer, context) triple with the gold chunk known by construction. Prompt in chapter (JSON `{fact, question}`).
- **Harder queries**: pick target chunk A → find similar chunks B, C (embeddings/keywords) that *don't* answer → LLM writes a question only A answers but reusing B/C's terms (distractor; financial-news example).
- **Filter**: hand-rate a subset for realism, use them as few-shot for an LLM rater (1–5 here is fine because it's *filtering data*, not measuring failures), keep realistic ones.

## Retrieval metrics
- **Precision@k** = relevant in top k / k. **Recall@k** = relevant in top k / all relevant. k depends on query (factoid k=1–2; synthesis 5–10). Binarize graded relevance by threshold.
- Stage 1 → care about **recall** more than precision.
- **MRR@k** = mean of 1/rank of the first relevant doc (0 if none in top k). Best when one fact answers the query.
- **Hit rate@k** (= Success@k): fraction of queries with ≥1 relevant doc in top k — **most practical starting metric**.
- **Lost in the middle** (N. F. Liu et al. 2024): 20 docs, U-shaped accuracy, >30 pt drop when the answer sits at position 10 → **order matters**, not just presence.
- Multi-hop questions → Recall@k or NDCG@k, not MRR.
- **NDCG@k** for graded relevance (0–3): DCG@k = Σ rel_i / log2(i+1); normalize by ideal DCG. Caveat: can reward perfectly ordered marginal docs → read alongside recall.
- Tip: **Recall@k for stage 1, NDCG@k for rerank.**

## Chunking as a tunable variable
- Too small = idea split; too large = noise + tokens. Fixed size + overlap (e.g., 256/128).
- **Grid search** chunk size × overlap → reindex → Recall@5/NDCG@5 (Table 7-1 hypothetical: 256/128 best; overlap helps every size; 512 worse).
- Alternatives: semantic/structural chunking (headings, paragraphs); **contextual augmentation** (prepend title/section headings to each chunk before embedding).
- (ShopEasy: FAQ entries / product records are naturally one chunk each → structural chunking already; contextual augmentation = include category/product name in the embedded text.)

## Generation quality
- **Faithfulness** (grounded in retrieved context, not parametric knowledge). Failure forms: **hallucination** (not in docs), **omission** (ignores relevant info that is there), **misinterpretation** (distorts it). Judge gets context + answer, checks **every claim is supported**.
- **Relevance**: answers what was asked (HOA fees vs taxes). Code check (mentions the query's entity/topic) or judge for open-ended.
- **Context swapping** (debug tool, not a scaled metric): replace retrieved docs with unrelated ones; if the answer barely changes, the LLM ignores retrieval. Fix is usually the prompt: "base your answer only on the provided documents" / "if the documents don't contain the answer, say so".

## Pitfalls
- Only end-to-end metrics → can't blame retrieval vs generation. Measure separately (Recall@k; faithfulness).
- **Overfitting to synthetic data**: too easy, mirrors chunk vocabulary, gold chunk may not be unique; skews extractive, misses multi-hop/judgment. ⚠ If Recall@k looks great on synthetic but users get bad answers → **add 20–30 real user queries from logs**.
- Wrong metric for the need (single fact → MRR; synthesis → Recall/NDCG).
- Ignoring chunking.
- Judging fluency/overlap without grounding.
- **Not separating retrieval correctness from answer correctness**: 2×2 (retrieval ok/answer wrong → generation bottleneck; retrieval failed/answer right by luck → parametric knowledge).

## Workflow
1 queries + gold chunks → 2 hit rate/Recall@k (coverage) + MRR/NDCG (ranking) → 3 faithfulness + relevance separately → 4 separate retrieval errors from generation errors → 5 chunking as a variable.
