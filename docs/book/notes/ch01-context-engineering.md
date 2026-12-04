# Ch 1 — Introduction to Context Engineering (notes)

Source: `docs/book/chapters/ch01.md`. Preface: `preface01.md`.

## Setup facts (Preface)
- Book pins **DSPy 3.3.0**, Python 3.12–3.14, managed with `uv`. Companion repo: `github.com/hammer-mt/context-engineering-dspy-book`. Newer DSPy may break experimental APIs used later.
- Default model in the book: `openai/gpt-5.6-luna`.
- `ProgramOfThought`, `CodeAct`, `RLM` need **Deno** (Pyodide sandbox for generated Python).
- Optional: MLflow (tracing, ch3/ch10), Redis cache (ch10), Qdrant (RAG, ch8), Playwright (ch11).
- Headline gains: 24%→51% QA with search, +10% retrieval, 66%→87% classification.
- DSPy gives: portable programs (any model), maintainable modules, self-improving prompts.

## Definitions
- **Context** = every token the model sees: system instructions, user messages, history, tool definitions + tool results, retrieved docs/memories, examples.
- **Context engineering** = programmatically curating what the model gets (retrieve, format, maintain) to maximize performance, minimize cost/errors, automatically at scale.
- Prompt engineering is a subset (text inside the prompt). Context engineering = the whole system around it. "Harness engineering" (runtime scaffolding) and "loop engineering" (how agent checks work / decides done) are folded into it.
- **Prompt debt**: tuning strings for today's model. Avoid it: build the system that defines, evaluates, optimizes the program, so a model swap = re-optimize, not rewrite.
- DSPy principle: define task by **inputs/outputs (Signature)**, not by prompt text. Modules form "text transformation graphs", parameterized, improved with dataset + metric.

## The 11 long-context failure modes (diagnose which one you have)
| # | Failure | What happens | Fix techniques |
|---|---|---|---|
| 1 | Context overflow | exceeds window → truncation/error, silent loss | editing, summarization, control flow, subagents |
| 2 | Token costs | each turn reprocesses all history; 50 turns ≈ $6.38 example | editing, summarization, prompt caching, shorter optimized prompts |
| 3 | Context distraction | model overfits to what's in context (8 casual emails → casual legal notice) | curate; fewer/representative examples |
| 4 | Lost in the middle | attention to start/end; middle ignored | RAG (only relevant), editing, put task at top & format at bottom |
| 5 | Prompt injection | retrieved/untrusted text carries instructions → exfiltration/tool misuse | guardrails; assume anything in context can leak |
| 6 | Context confusion | irrelevant content (esp. too many tool defs) → wrong tool | **tool loadout**: narrow tools per step |
| 7 | Context fragmentation | related facts scattered → not connected | group by theme, structured state view |
| 8 | Context clash | info arrives step by step, early assumptions stick (−39% when split across turns) | give full context at once; control flow |
| 9 | Context drift | original goal diluted over long run (−70 pts possible) | persistent goal state (Codex `/goal`), memory offloading, reload system prompt |
| 10 | Context poisoning | hallucination enters context/scratchpad, reused forever (Pokémon TEA) | guardrails on what enters memory; validate before writing |
| 11 | Context underspecification | too little/vague → model fills gap with training priors; "fighting the weights" may need overspecifying | define categories, edge cases, output spec; prompt optimization; few-shot |

## The 11 techniques (each can cause rot if done badly)
1. **Context editing** — remove/reformat past context. Drop or plain-text tool-result JSON, summarize thinking blocks. Advanced: keep a **structured dict of state** compiled into the prompt before each call → easy pruning. Detect topic change → drop old topic, reload a task-specific system prompt.
2. **Context summarization** — condense (like `/compact`). The compaction prompt itself is an optimizable program. Bad summaries cause drift → persist the objective separately as durable state.
3. **Memory offloading** — scratchpad/file outside context, read at the right time. Risk: persists poisoned info. Advanced form: `dspy.RLM` (prompt is a variable in a Python env).
4. **Prompt optimization** — error analysis + iterate until every line contributes. Example: 1,784-token hype prompt 64% → 43-token prompt 67%. Hype words ("EXPERT", "$500 tip") did nothing.
5. **Few-shot learning** — examples fix format/underspecification; must be representative of real distribution; too many → distraction; inconsistent examples → clash.
6. **RAG** — lexical (BM25/keyword), dense/semantic, or agentic search (model navigates via tools). Retrieval must be optimized itself; wrong retrieval hurts more than helps.
7. **Tool loadout** — only the tools needed for this step; or RAG over tool descriptions (124 → 3 tools). Cursor −46.9% tokens.
8. **Guardrails** — input regex/keyword filters, output classifiers, lifecycle hooks (PreToolUse). Prompt-only rules are beatable. Layer input + output.
9. **Control flow** — plain Python decides which module runs and what context it gets. Each stage gets only its own context/tools; each stage optimized independently (blog example: 5 stages never > 2,891 tokens).
10. **Subagents** — isolated worker contexts, report back only the result. Orchestrator → specialists (book's own example is **customer support**: TechnicalAgent / BillingAgent with their own context+tools, orchestrator synthesizes).
11. (RLM as specialized subagent: splits big input in a code env, not by role.)

## Key takeaways for ShopEasy
- Workflow vs agent = who decides the next step. Production systems are mostly deterministic workflows of prompts.
- Build on a modular framework so you can swap models/techniques.
- Customer-support orchestrator with scoped specialists is the book's canonical subagent example.
