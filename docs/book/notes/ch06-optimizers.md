# Ch 6 — Deep Dive into Prompt Optimizers (notes)

Source: `docs/book/chapters/ch06.md`. Benchmark: 300 AI-detection passages (150 human/AI pairs), **pair-grouped frozen split** 160 train / 60 val / 80 locked test (pairs never cross splits → no leakage). Baseline luna 53.75% test. Runs cost ~$0.60–$1.15, 5–29 min.

## Rules of thumb (author's decision tree)
1. <10 examples → `BootstrapFewShot` (fast, cheap, 80–90% of the way).
2. ≥10 examples → **GEPA (default)**: learns general rules, readable instructions.
3. ≥50 examples of varying quality → `BootstrapFewShotWithRandomSearch` (classification with many edge cases).
4. ≥200 + big budget, optimize instructions AND demos → `MIPROv2`.
5. High-volume / privacy / offline → `BootstrapFinetune` (distill to open model).
6. High-stakes, low-volume → `Ensemble` (2–3x inference cost).
Always start simple; add complexity only when numbers justify it. **Optimization is an experiment, not a guarantee** (SIMBA regressed −6.25pp).

## Results table (locked test)
| Optimizer | Test acc | Uplift | Opt cost | Time |
|---|---|---|---|---|
| baseline | 53.75 | 0 | 0 | 0 |
| LabeledFewShot k=4 | 67.50 | +13.75 | $0 | 0s |
| BootstrapFewShot | 67.50 | +13.75 | $0.003 | 4.5s |
| BootstrapRS | 65.00 | +11.25 | $0.88 | 19 min |
| **KNNFewShot** | 72.50 | +18.75 | $0 | 0s |
| COPRO | 56.25 | +2.5 | $0.82 | 19 min |
| MIPROv2 light | 66.25 (val 80!) | +12.5 | $0.85 | 4.8 min |
| **GEPA light** | **80.00** | **+26.25** | $0.58 | 10.3 min |
| SIMBA | 47.50 | −6.25 | $1.14 | 5.4 min |
| Ensemble (3) | 70.00 | +16.25 | $0.89 | 19 min, latency 4.8s |
| BootstrapFinetune (Qwen 0.5B) | 70.00 | +18.75 vs 51.25 | $0.87 | 17 min |
| BetterTogether | 65.00 | +13.75 | $0.84 | 29 min |
- MIPROv2 val 80% → test 66% = **validation overfitting**; never report the selection set as final score.
- Optimizer state (demos) mutates the module and is used at inference.

## Few-shot optimizers
- `dspy.teleprompt.LabeledFewShot(k=4).compile(prog, trainset=...)` — random demos, no metric. Free; adds tokens to every call.
- `BootstrapFewShot(metric, max_bootstrapped_demos=2, max_labeled_demos=2, max_rounds=1)` — runs program on train, keeps passing traces as demos. Optional `teacher` for long/creative outputs.
- `dspy.BootstrapRS(..., num_candidate_programs=8, num_threads=...)` + `valset` — random configs incl. zero-shot; first "real" optimizer that validates.
- `KNNFewShot(k=4, metric, trainset, vectorizer=dspy.Embedder(fn))` — **retrieves nearest demos per input at inference**. Great for diverse niche data, keeps context small; only useful in production (dynamic prompt). Moves work into inference latency.
- Optimizers live in `dspy.teleprompt` (old name "teleprompters").

## Instruction optimizers
- Use a smarter teacher (`prompt_model`/`reflection_lm`). Instruction optimization usually cheaper per call and more generalizable than many demos; default for creative tasks and expensive models.
- COPRO (breadth, depth, coordinate descent) — outdated. Readable prompt ≠ effective prompt; always evaluate.
- `MIPROv2(metric, prompt_model, task_model, auto="light", max_bootstrapped_demos, max_labeled_demos)` — Bayesian, program+demo-aware. Set demos=0 for pure instruction opt. `light` = 3 instruction + 6 few-shot candidates, ≤100 val. Cost can balloon.
- **GEPA**:
```python
dspy.GEPA(metric=exact_match_with_feedback, auto="light", reflection_lm=teacher_lm,
          reflection_minibatch_size=3, num_threads=4, candidate_selection_strategy="pareto",
          use_merge=False, track_best_outputs=True, track_stats=True, seed=42)
```
  - Exactly one of `auto` / `max_metric_calls` / `max_full_evals`. auto light/medium/heavy ≈ 6/12/18 target candidates.
  - **Tips**: start light while validating metric/feedback/data → medium if still improving → heavy for final run. Fixed budget: `max_metric_calls` = 15–30 × len(valset). Keep minibatch 3. **`use_merge=True` for multi-predictor programs.** More threads = speed, not budget.
  - GEPA 0.1.4 parallel proposals: `SameParentSampling`, `IndependentSampling`, `PxNSampling` (faster wall time, same cost).
  - Trainset → failures/feedback for mutations; valset → scores candidates/Pareto front; separate locked test for the final number.
  - Winning prompt ≈1,200 words, no demos (signals, cautions, calibration cases, checklist).
  - **Custom instruction proposer** to cap length (important for latency!):
```python
from gepa.core.adapter import ProposalFn
class WordLimitProposer(ProposalFn):
    def __call__(self, candidate, reflective_dataset, components_to_update): ...  # returns {name: new_instruction}
dspy.GEPA(..., instruction_proposer=WordLimitProposer(max_words=50))
```
    Evaluate the short version as a separate program (may lose accuracy).
- SIMBA(bsize, num_candidates, max_steps, max_demos, prompt_model) — no valset → overfits; regressed here (but won the author's voter-persona case in ch2).

## Fine-tuning
- `BootstrapFinetune(metric, train_kwargs, exclude_demos=True)` + `teacher=` — teacher traces that pass metric become training data (140/160 accepted); LoRA on Qwen2.5-0.5B, local Apple MPS. Rarely used by author; needs GPU/infra; wins at scale/privacy.
- `BetterTogether(metric, p=prompt_opt, w=weight_opt)`, `strategy="p -> w"` — not additive here. Can substitute cloud fine-tuning (OpenAI/Replicate) then reoptimize prompts.

## Ensemble (program transformation)
```python
def boolean_majority(preds): return dspy.majority(preds, field="is_ai", normalize=lambda v: str(v).lower())
dspy.Ensemble(reduce_fn=boolean_majority).compile([p1, p2, p3])      # size=2 → random 2 of 3
```
Needs **diverse** members; beat each member but not KNN/GEPA; 3x latency.

## When optimization fails
Revisit model, metric, more examples → rerun. If still failing after a few runs → **module problem**: add/reformat context or split into more stages (ch7).

## For ShopEasy
- GEPA default for router/specialists/responder; `use_merge=True` for the multi-predictor supervisor program; WordLimitProposer to keep voice prompts short (latency + TTFT).
- KNNFewShot is attractive for intent routing with diverse utterances but adds embedding latency per turn — measure.
- Ensemble/BestOfN only for offline/after-call (refund reflection, call grading), never in the live voice turn.
- Freeze splits grouped by **scenario/conversation** (like pair-grouping) so turns from the same conversation don't leak across splits.
