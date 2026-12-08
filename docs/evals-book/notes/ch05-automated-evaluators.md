# Ch 5 — Implementing Automated Evaluators (notes)

Source: `docs/evals-book/chapters/ch05.md`. Figures: 5-1 judge-building workflow; 5-2 true-success-rate workflow; 5-3/5-4 how TPR/TNR bias the raw rate. This is the core chapter for our Phase 19 datasets.

## What to measure
1. List failure modes from error analysis (Table 5-1: missing SQL constraints, incorrect aggregation, **invalid tool usage** (fabricated tool names), incomplete email, persona-tone mismatch, **incorrect tool sequencing**, **unjustified tool calls**, location ambiguity).
2. **"Fix ambiguity first, then measure generalization."** Specification failures → edit the prompt, **don't build an evaluator** (wasted effort; and an eval on an under-specified task measures how well the LLM reads your mind).
   - fn2: teams build evals for preferences they never wrote in the prompt (conciseness, structure) → first write the instruction; evaluator only if still failing.
   - fn3: **tool specification gaps** are "just fix" items (e.g., no reschedule tool exposed → add it).
   - Generalization candidates: constraint clearly given but dropped; persona given but tone wrong; nonexistent tool called with well-defined tools.
3. For each significant generalization failure, try to design **both a reference-based and a reference-free metric** (Table 5-2):
   - Reference-based: curated input + ideal output; compare (e.g., SQL AST vs golden AST; tool-call sequence vs reference trace; disambiguated entity IDs vs truth). Invaluable during iteration and **for CI** (ch9).
   - Reference-free: intrinsic rules (regex/AST for mandatory keywords; **static schema check that every tool name exists in the registry**; geocoding consistency). **Can run at scale on unlabeled data, even online** → monitoring.
   - **Executability checks**: run the output (SQL on a test DB; simulate tool calls) — "does it work", not "does it look right".

## How to measure: one evaluator per failure mode
- **Code evaluators** when objective: parse structure (JSON/SQL), regex required/forbidden phrases, count structure, execute the tool call and check no error, logical checks. Fast, cheap, deterministic, interpretable.
- **LLM-as-judge** when interpretation/nuance (tone, faithfulness, helpfulness). Separate LLM from the app. **Narrow, binary** tasks only. Bias, inconsistency, cost → needs calibration vs humans.
- Judge biases (Zheng et al. 2023, LMSYS): **position bias** (pairwise; GPT-4 ~26%), **verbosity bias**, **self-enhancement bias** (same model judging itself rates higher → use a different model family as judge).

## Judge prompt: 4 components
1. One well-scoped criterion (not "is it good" but "tone appropriate for luxury buyer").
2. Precise Pass (failure absent) / Fail (failure present) definitions from error analysis.
3. **Few-shot examples** of clear Pass and clear Fail, **from human-labeled traces (train split)**. For non-binary scales, an example for every scale point. Performance plateaus after 1–8 examples.
4. Structured output: JSON `{"reasoning": 1–2 sentences, "answer": "Pass"|"Fail"}`.
(Example 5-1 full tone template in chapter.)

## Data splits for the judge (it's a classifier trained by prompt)
- **Train 10–20%**: pool for few-shot examples (clear cases).
- **Dev 40–45%**: measure after every prompt edit; **never in the prompt**.
- **Test 40–45%**: touched **once**, after freezing the prompt → unbiased TPR/TNR.
- Dev and test each need **30–50 Pass and 30–50 Fail** (imbalanced vs real prevalence on purpose).
- fn8: easiest path = **one trusted domain expert labels 100–200 traces** (no IAA needed); otherwise 20–50 collaborative to fix the rubric, then one person labels the rest.
- fn10: common mistakes = no held-out set, or reporting **dev accuracy as true accuracy**.

## Refinement loop
Baseline prompt → run on dev → **TPR = p/P** (true Passes called Pass), **TNR = f/F** (true Fails called Fail) → inspect false passes / false fails → clarify wording, swap examples, add missing failure types to train → repeat.
- Why TPR/TNR not precision/recall: the goal is estimating the **true pass rate**; a judge can only misestimate it by missing Passes or passing Fails.
- Stop when **TPR and TNR > 90%** (tune to costs: missing a real failure may be worse).
- DSPy can automate this, but **iterate manually first** (intuition; and you may decide to change labels).
- Stalls → stronger model; **decompose the criterion** into atomic judges; better/more diverse train examples. Trust your labels (fn14: never outsource labeling to people/LLMs with no app context).

## True success rate with an imperfect judge (Rogan–Gladen 1978)
1. TPR, TNR on **test** set.
2. Run judge on m unlabeled (production) traces, k Pass → p_obs = k/m.
3. **θ̂ = (p_obs + TNR − 1) / (TPR + TNR − 1)**, clip to [0,1]. If denominator < 0.05 → judge ≈ random, don't correct.
4. **Bootstrap 95% CI**: resample (label, pred) test pairs with replacement B times (code uses 20,000), recompute TPR*/TNR*, θ̂*, take 2.5/97.5 percentiles.
- Code `estimate_success_rate(test_labels, test_preds, unlabeled_preds, B)` in chapter; open-sourced as **`judgy`** (numpy only).
- Table 5-4: both high → accurate, tight; high TPR / low TNR → estimate shifts down, wider; low TPR / high TNR → shifts up, wider; both low → unreliable.
- Judge errors mostly **widen the CI**, correction removes the bias; **improving TPR narrows the CI most** (θ̂ ≈ p_obs/TPR when TNR=1).
- **Shipping decisions use the CI lower bound**: θ̂ 0.87 [0.81, 0.93] vs threshold 0.85 → not enough evidence if 81% would harm users; collect more test data or improve the judge. "Width of the interval, not just the point estimate, decides."

## Group-wise metrics (optional)
Success@k / Pass@k (≥1 of top k correct), Precision@k, Recall@k, embedding cosine similarity to reference, **diversity = average pairwise similarity** over a chosen pair set P (e.g., today vs last 7 days only).

## Pitfalls
1. **No examples in the judge prompt.**
2. Many criteria in one Pass/Fail → split.
3. **Skipping alignment** ("judge will just work"); judges aren't pretrained on your product's values.
4. **Leakage**: few-shot traces also in the eval set.
5. **Not revisiting**: drift, new failure modes, LLM updates → **re-run alignment regularly (e.g., weekly)**: label a handful of fresh traces, recompute TPR/TNR, check CI width; add new failure examples to all 3 splits.
6. **Judge stochasticity**: run the judge 3–5× (temp > 0) on the same trace; **label flips = ambiguous criterion** → more detail/examples.

## Workflow summary
Per failure mode: automatic metric → code where precise → judge where judgment → **validate every judge with TPR/TNR on held-out test** → Rogan–Gladen + bootstrap CI → maintain (weekly re-alignment).
