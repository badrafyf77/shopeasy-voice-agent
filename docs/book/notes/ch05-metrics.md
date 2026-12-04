# Ch 5 — Evaluation Metrics (notes)

Source: `docs/book/chapters/ch05.md`.

## Core principles
- **Never let the agent doing the work evaluate itself.** 7 failure patterns from 500+ agent sessions: shortcut spiral 23%, confidence mirage 19% (claims verified without evidence), good-enough plateau 15%, tunnel vision 14%, phantom verification 12%, deferred debt 9%, hollow report 8%.
- PowerPoint story: programmatic checks passed (names + images present) but pairing was wrong. Fix: render slides to PNG → vision judge (Haiku). Full deck $62/1h → test components separately, but **evaluate the finished product end-to-end in the form the user experiences it**.
  → For ShopEasy: evaluate the **spoken output / full call**, not only module outputs.
- Before handing a metric to an optimizer ask: do weights reflect business value? can shortcuts game it? do averages hide critical failures? is tolerance right? can the program access hidden solutions?
- **Test each metric on: a clearly good output, a clearly bad output, a shortcut that looks right without doing the work.** "Judge the judge."
- Every real app needs custom metrics. "Vibes are just an expensive, highly accurate scoring function."
- 3 categories: string comparison · semantic similarity · LLM-as-a-judge. Combine several; panels of judges.

## String comparison
- Exact match; built-in `dspy.evaluate.metrics.answer_exact_match` (normalizes punctuation/whitespace).
- **Regex** for structure/format (≥3 `##` headers) or required keywords (`\b` word boundaries, partial credit = matches/total). Near-instant, free → run many times.
- Edit distance (Levenshtein, `threshold=3`): OCR/spelling; ignores meaning; author rarely uses it.

## Semantic similarity
- `embedder = dspy.Embedder("openai/text-embedding-3-small", api_key=...)`; `embedder([text])[0]` → 1536-dim.
- Cosine similarity `np.dot(a,b)/(norm(a)*norm(b))`; >0.8 = strong similarity. Metric: `similarity >= threshold`.
- Multi-field: average per-field similarity; or **custom weighted object score** (bool exact for flags, similarity for text, regex for format).
- Cost $0.02/M tokens. **Cache embeddings** (deterministic): md5(text) → pickle or vector DB.
- BLEU (n-gram precision, nltk), ROUGE-L (recall, summarization), Token F1 (QA spans). Embeddings usually better for DSPy tasks.

## LLM-as-a-judge
- Judge is itself a prompt to optimize. Biases: sycophancy, self-preference, middling scores. Evaluate the evaluator.
- **Human-in-the-loop: make yourself the metric.** `human_metric` prints input/output, asks y/n + **reasoning ("why" more valuable than yes/no)**, appends to `judge_dataset.jsonl`, returns score. Run `dspy.Evaluate(..., num_threads=1)` on 20. Collapses evaluation + dataset creation.
- Load jsonl → `dspy.Example(question, answer, is_good, reasoning).with_inputs("question","answer")`.
- **Training the judge**: Signature `JudgeQuality(question, answer, gold_answer -> is_good: bool, reasoning)`; metric `pred.is_good == example.is_good`; `dspy.BootstrapFewShot(metric, max_bootstrapped_demos=8, max_labeled_demos=8).compile(student=ChainOfThought(JudgeQuality), trainset=first40)`; validate on held-out. **Trust only at 80–90% agreement; >20% disagreement → collect more data.**
- **Evaluator-optimizer**: wrap judge → `dspy.Prediction(score=1.0 if is_good else 0.0, feedback=result.reasoning)`; `dspy.GEPA(metric=..., reflection_lm=..., auto="medium")`.
- **Cost**: 30 candidates × 50 val = 1,500 judge calls ≈ $0.96 luna / $6 sol. Cache hits 90% cheaper. Smoke-test 1–2 rounds before forecasting.

## Panel of judges
- **Criteria rubric** (fix judge underspecification): one Signature with multiple int 1–5 outputs (clarity, persuasiveness, brand_fit, emotional_appeal) + reasoning; average and normalize `(avg-1)/4`.
- **Weighted scoring**: weights (sum 1.0) applied in code; agree weights with domain experts; check best/worst outputs graded correctly. One call for all criteria = cheaper; separate judge per criterion = more independence.
- **Multi-predictor (trace-aware) feedback**: during optimization `trace` = list of `(predictor, inputs, outputs)`; `pred_name` like `"generate_query.predict"`, `pred_trace[0]` gives that predictor's inputs/outputs. Return per-step targeted feedback so GEPA fixes the right predictor. Use for multistep pipelines/debugging/GEPA; skip for single predictor or when eval time critical.
```python
def metric(example, pred, trace=None, pred_name=None, pred_trace=None):
    ok = ...
    if trace is None: return ok
    fb = []
    if pred_name == "generate_query.predict" and pred_trace:
        _, inputs, outputs = pred_trace[0]; ...
    return dspy.Prediction(score=float(ok), feedback="\n".join(fb) or "Correct!")
```
- Multi-hop example uses `dspy.ColBERTv2`, `dspy.Retrieve(k=3)`, string signatures `"question -> query"`.

## Metric choice table (5-1)
| Task | Metric | Cost |
|---|---|---|
| classification / exact QA | exact match | $0 |
| extraction / format | regex | $0 |
| summarization / paraphrase | embeddings | ~$0.01/1k |
| creative / subjective | LLM judge (80–90%) | ~$0.05/opt |
| multidimensional | panel of judges | ~$0.25/opt |

Principles: start simple; validate judge agreement; return feedback for GEPA. With a good metric you can synthesize unlimited data (keep outputs that pass). "Evals are all you need."

## For ShopEasy
- Routing/intent, tool choice, refund decision → exact match (free).
- Voice-style rules (no lists/markdown, length, no competitor names) → regex/code metrics (free, also reusable as runtime guardrails).
- FAQ answers → semantic similarity vs gold + groundedness judge.
- Whole-call quality → rubric panel (task resolved, policy followed, tone, brevity, safety) with weights; trace-aware feedback per predictor (router vs specialist vs responder).
- Human-in-the-loop metric to label first 20–50 calls ourselves.
