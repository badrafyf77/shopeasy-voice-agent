# Ch 3 — DSPy in Eight Steps (notes)

Source: `docs/book/chapters/ch03.md`. Use case: humanize AI text (TextTransformer) + LLM judge (AIDetector). **Evaluator-optimizer pattern** for fuzzy tasks.

## The 8 steps (the author's process for EVERY program)
1. Configure LM + tracing
2. Specify Signatures
3. Build modules
4. Explore a few examples (≥3 real inputs, vibe check, `lm.inspect_history(n=1)`, traces)
5. Collect dataset
6. Define metrics
7. Establish baseline (judge first, then task)
8. Optimize → evaluate → test & iterate

## Step 1: config + tracing
```python
lm = dspy.LM("openai/gpt-5.6-luna", api_key=..., temperature=1, max_tokens=32000); dspy.configure(lm=lm)
import mlflow
mlflow.set_tracking_uri("http://127.0.0.1:5000"); mlflow.set_experiment("..."); mlflow.autolog()
```
- MLflow (`mlflow server`) captures program → module → Signature → LM call levels, tokens, latency. Strongly recommended, esp. during optimization. Keeps traces for later error analysis/annotation.

## Steps 2–3: Signatures + modules
- Porting from another framework: identify inputs/outputs first; that's often all you need. Simple docstring is usually enough.
- **Neutral field names** for judges (`text`, not `ai_text`) to avoid biasing.
- Always wrap in a `dspy.Module` class with `forward` (author's habit). Optimizers can be **program-aware**: names matter. Convention: modules named like products (`TextTransformer`), Signatures named by the task (`HumanizeAIText`).
- Build incrementally: simplest program first; add complexity only when needed.

## Step 4: explore
- `lm.inspect_history(n=1)` shows the exact system/user message and response. ChainOfThought reasoning reveals why it failed.

## Step 5: dataset
- 5–10 examples for basic optimization; 200+ to avoid overfitting.
- Build with domain expert / stakeholders / real user interactions. Same inputs/outputs as the program **plus extra annotation fields** (e.g. `notes` explaining why the label is right) → later fed to GEPA as feedback.
- Dicts → CSV with pandas (`df.to_dict(orient="records")`) → `dspy.Example(**ex).with_inputs("text")`.
- **Label leakage warning**: check classes have similar counts, lengths, topics, or the judge learns shortcuts.
- Seeded shuffle, 50/50 for small sets. Optional held-out testset.

## Step 6: metrics
- Exact match + GEPA feedback:
```python
def exact_match(example, response, trace=None, pred_name=None, pred_trace=None):
    score = 1 if example.is_ai == response.is_ai else 0
    if pred_name:                       # GEPA is asking → give text feedback
        return dspy.Prediction(score=score, feedback=example.notes)
    return score
```
  `trace` filled during optimization; `pred_name` = predictor being optimized; `pred_trace` required for GEPA.
- **LLM-judge metric**: call the judge module inside the metric; feedback string = judge reasoning + similar example + expert notes.
- **Metric factory** `make_llm_judge(judge_module)` returns a metric → swap in an improved judge later.
- Double-check score direction (easy to invert).
- **Test the metric itself** on dataset examples before optimizing.
- **Reward hacking test**: feed unchanged input and a meaningless answer ("hi"); if it scores well, the metric is hackable → add e.g. semantic-similarity check.

## Step 7: baseline
- `dspy.Evaluate(devset=..., metric=..., num_threads=4, display_table=True, display_progress=True)(program)`.
- Evaluate the **judge first** (85% here). >80% is "directionally useful". If not: stronger model, better instructions, change input fields, relabel ambiguous data, or optimize the judge as its own program.
- Then evaluate task with the judge (60%).

## Step 8: optimize
- Teacher/student: `smart_lm` (gpt-5.6-sol) as `reflection_lm`; task runs on cheap luna.
```python
dspy.GEPA(metric=exact_match, max_full_evals=3, num_threads=4, track_stats=True, use_merge=False, reflection_lm=smart_lm)
optimized = optimizer.compile(AIDetector(), trainset=trainset, valset=valset)
```
  10 train + 10 val works because reflection LM is strong. `max_full_evals=10` recommended (3 for demo).
- Save/load: `optimized.save("./dir/", save_program=True)`; `dspy.load("./dir/", allow_pickle=True)`. Always save after expensive optimization. DSPy caches LM responses locally by default.
- Results: judge 85%→100%; transformer vs stronger judge 40% (~60 calls, 11 min). Optimized prompts are long but every token is tested.
- **Evaluator-optimizer loop**: improve judge, then improve task against it, repeat ("infinite improvement loop").
- If baseline is already near-perfect there's no headroom: consider a cheaper model before optimizing.

## Inference-time: BestOfN
```python
def reward(args, pred) -> float:   # NOT a metric: (args, pred), no gold labels; must never raise
    try: return 0.0 if judge(text=pred.human_text).is_ai else 1.0
    except Exception: return 0.0
dspy.BestOfN(module=prog, N=5, reward_fn=reward, threshold=1.0)   # stops early when a sample passes
```
  40%→50% for up to 5x cost. DSPy makes the cost/quality trade-off measurable.
- Model swap = `dspy.configure(lm=other_lm)` then re-evaluate.

## Takeaways for ShopEasy
- Judge-first: build + validate every LLM judge against labeled data before using it as a metric.
- Keep `notes` column in datasets → feedback to GEPA.
- Reward-hacking test on every metric (e.g. short empty reply scoring well on a "concise" metric).
- BestOfN/Refine are latency-expensive → avoid on live voice path; fine for offline/after-call work.
