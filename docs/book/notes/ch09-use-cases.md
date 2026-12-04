# Ch 9 — Real-World Use Cases (notes)

Source: `docs/book/chapters/ch09.md`. Each case = failure mode → technique → DSPy feature.

| Use case | Failure modes | Techniques | Pattern | DSPy |
|---|---|---|---|---|
| Sentiment classifier | underspecification | few-shot, prompt opt | classification | CoT, BootstrapRS |
| Invoice extraction | distraction, token cost | few-shot, prompt opt | parallelization | majority, GEPA |
| Marketing generator | distraction | few-shot, prompt opt | prompt chaining | Signatures, semantic eval |
| News research | overflow, lost-in-middle, fragmentation | RAG, summarization, editing | prompt chaining | ReAct + web search |
| Fashion video | context clash | tool loadout, control flow | evaluator-optimizer | Refine, multimodal |
| **Customer service RAG** | **confusion, prompt injection** | **RAG, tool loadout, guardrails** | **routing, autonomous** | **ReAct, retrievers** |
| Financial analyst | overflow, poisoning, drift | editing, loadout, RLM | orchestrator-workers | RLM, trajectory eval |

## 1. Sentiment classifier (underspecification)
- `dspy.ChainOfThought("text -> sentiment")`. Labels define meaning ("insane pricing, cheapest" = positive). Label 50–100 real posts, prioritize disputed edge cases.
- `BootstrapFewShotWithRandomSearch(metric, max_bootstrapped_demos=4, max_labeled_demos=8, num_candidate_programs=10)`, 80/20 train/val. 10–50 examples: <50% → 85–95% without touching instructions.
- **When stakeholders disagree: add examples before changing Signature/metric.** Most disagreements vanish by 20; by 50 only true ambiguities left.

## 2. Invoice extraction (distraction + cost)
- 8-field Signature + `rationale` output first. 3 few-shot examples teach label variants ("Bill To"/"Invoice To" → billed_to).
- **Partial-credit metric**: per field 0.5 presence + 0.5 correctness, averaged. "Partial credit vs binary is almost always the difference between useful optimizer signal and not." Shift to 0.3/0.7 if correctness matters more.
- Majority per field: `dspy.ChainOfThought(Sig, n=3)` → `dspy.majority(result, field=f, normalize=casefold)` → rebuild `dspy.Prediction(**votes)`. Recurring 3x output cost.
- GEPA (`auto='light'`) = pre-computed reasoning, one completion at inference. Inspect `for p in prog.predictors(): print(p.signature.instructions)`. Real project: 39 invoices, 26% → 71% in ~30 min, 9 revisions. Learns rules like "missing bank details → empty string, don't guess".
- Table 9-2: few-shot (bigger input) vs majority (3 completions) vs GEPA (one-time cost). Pick the cheapest that reliably hits target on held-out data; GEPA usually beats majority at lower inference cost.

## 3. Marketing generator (distraction)
- Concrete `STYLES` dict + 3–5 `STYLE_REFERENCES` per style: ground generation (few-shot) AND serve as eval targets.
- `StyleAwareContentGenerator(topic, style_guide -> content)`; better: **style transfer as a final separate step** (`StyleTransfer(original_content, target_style -> transformed_content)`) — chain: style profile → transfer → evaluate.
- Metric: average cosine similarity to references (clamped 0–1). +5–15% style consistency with BootstrapFewShot. LLM judge more trustworthy; embeddings much cheaper complement.

## 4. News research (overflow, lost in middle, fragmentation)
- 3-stage chain: `GenerateResearchQueries(topic -> queries: list[str])` (docstring: specific, answerable, non-overlapping, ordered by importance) → `dspy.Parallel` over `dspy.ReAct(ResearchQuery, tools=[web_search], max_iters=5)` → `SynthesizeNewsBrief` (docstring: identify conflicts, prefer better-supported/recent, **preserve unresolved disagreements, don't let last completion win silently**).
- Decomposition found by reading failure modes in traces.
- **Chunking**: 500–1,000 tokens, 50–100 overlap, split on semantic boundaries (paragraphs), tokenizer-aware splitter.
- **Recursive summarization**: summarize chunks → summarize summaries (50k → 10k → 2k). Lossy: cross-chunk relationships lost (fragmentation again) → RLM when evidence isn't local.

## 5. Fashion video (context clash)
- Optimizing one stage alone can worsen end-to-end. DSPy controls prompt generation; image/video APIs are black-box tools.
- Vision judge `ImageQuality(concept, image: dspy.Image -> matches_concept, visual_appeal, overall_score 1–10)`; `image_reward = overall/10`; `dspy.Refine(module=ImageGenerator(), N=3, reward_fn=image_reward, threshold=0.8)` → +20–30% evaluator score. Catch problems **before the expensive step**. Tune `threshold` for cost.

## 6. Customer service RAG agent ← closest to ShopEasy
- First 80% in a week; guardrails/edge cases take months.
- **Separate narrow tools**: `search_docs(query, k=2)` (policies) vs `get_orders(user_id, limit=3)` (account). Lesson: 12 overlapping tools → agent called nearly all for every query.
- **Injection guardrails, two layers**: regex `INJECTION_PATTERNS` (ignore instructions, disregard, you are now/act as/pretend/roleplay, `system|admin|developer:`, reveal prompt, `<system>` tags) — zero cost/latency; plus LLM `InjectionDetector(message -> is_injection: bool, reason)` with CoT.
- **"Detection is a speed bump, not a wall."** Indirect injection via `search_docs`/`get_orders` results → treat user input, retrieved docs, tool results as **untrusted data**.
- **Containment does the real work**: narrow least-privilege tools; **validate tool args outside the model; authorization in deterministic code; confirmation before any state-changing action**. Detectors for logging/review, not authorization. **Log every detector trigger and review regularly.**
- **Privacy output guardrail**: Microsoft Presidio `AnalyzerEngine().analyze(text, language="en")` + `AnonymizerEngine().anonymize(...)` → `redact_pii` on every answer.
- Wrapper module:
```python
class CustomerServiceAgent(dspy.Module):
    def __init__(self):
        super().__init__()
        self.agent = dspy.ReAct("query, user_id -> answer", tools=[search_docs, get_orders], max_iters=5)
    def forward(self, query, user_id):
        if detect_injection_regex(query) or detect_injection_llm(query):
            return dspy.Prediction(answer="I can't help with that request.")
        result = self.agent(query=query, user_id=user_id)
        return dspy.Prediction(answer=redact_pii(result.answer))
```
  Complements (not replaces) authorization inside each tool.

## 7. Financial analyst (overflow, poisoning, drift)
- Dumping a parsed 10-K = editing format not volume; need ~2%.
- `ProgramOfThought(FinancialAnalysis)` for arithmetic (executed, not generated), but data must already be in context.
- `dspy.RLM("documents, question -> answer", max_iters=10, max_llm_calls=50, sub_lm=luna)` searches, `llm_query` on excerpts, computes in Python, traceable.
- PEEK (Khattab): small self-updating context map in prompt; community DSPy port; Ax `AxAgentContextMap`.
- **Trajectory evaluation**: `TrajectoryJudge(question, documents, trajectory -> poisoning_detected, drift_detected, reasoning)`; metric: wrong answer 0 (cheap deterministic check first, `math.isclose(rel_tol=0.05)` after number parsing) → poisoning 0.3 → drift 0.7 → clean 1.0. Catches "correct by coincidence". RLM exposes `pred.trajectory` for standalone eval. **Hand-label clean/poisoned/drifting trajectories to validate the judge first.**

## Production needs (bridge to ch10)
Observability · deployment API · UI for non-technical iteration · decide if DSPy is in runtime or only in build tooling.

## For ShopEasy
- Our refund decision = invoice-style partial-credit metric over fields (decision, amount, order_id, reason).
- Customer-service wrapper pattern verbatim: regex + LLM injection check → specialists → Presidio redaction → speaking checks → TTS.
- Indirect injection: FAQ docs and order notes are untrusted; tool outputs never treated as instructions.
- Refund = state change → code-level confirmation + human approval queue.
- Trajectory judge for poisoning/drift on long calls (offline eval).
- After-call summary: chunk/recursive summary not needed (calls are short) — keep simple.
