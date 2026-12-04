# Ch 4 — Strategies for Collecting Datasets (notes)

Source: `docs/book/chapters/ch04.md`. Private benchmarks = "most important IP a firm creates" (Nadella). 10–50 well-chosen examples + optimizer often beat hand prompts. Running example: **customer-support ticket router** (very close to ShopEasy).

## 4 approaches (use more than one)
Error analysis · Domain experts · Third-party datasets · Synthetic bootstrapping.

## 1. Error analysis (start here, before collecting more data)
1. **Manually review + annotate**: run baseline on 20–50 real (or 5–10 typed) inputs; read the actual text, not metrics. Don't automate, don't bring expert yet. Ask: expected? what don't I like? what's gold?
   Record `pred_*` (model) vs `gold_*` (human) + `notes` rationale per mistake. (Convention: pred_/gold_.)
2. **Categorize errors**: boundary confusion · missing context · overgeneralization · underspecification. Count per category (table). Keep reviewing until **theoretical saturation** (no new categories appear).
3. **Define a dataset** covering each failure mode multiple times.
- **DON'T add edge cases as rules in the prompt** (500-word exception lists → distraction/conflicts, regressions elsewhere). **DO add them as training examples** and let the optimizer find rules + prove they help.
- Even without notes, 1/0 like/dislike labels help.
- Good dataset = **representative, diverse, fixed** (doesn't change between experiments).
- Structure: clear cases + boundary cases + ambiguous cases.
- Split **50:25:25** train/val/test (`random.Random(2024).shuffle`). Check val/test still cover every category; use **stratified split** or manual assignment for rare ones. Too small → skip test, 50/50.
- After each optimization, evaluate on test vs baseline (test never seen by optimizer).
- **Document ambiguous boundary cases** (`needs_clarification`, `default_routing` conservative choice, `reasoning`). They show where the task definition is incomplete → may need new Signature fields (`urgency_level`, `needs_human_review`) or a follow-up question. Ask Claude Code/Codex to suggest more categories.

## 2. Domain experts
- Align your team's notes first.
- Expert time is expensive → **build a judge that mimics the expert**: 50–100 expert-labeled good/bad examples, validate judge agrees **80–90%**, then use judge to drive optimization; expert sense-checks periodically. (Subjective task, but classification of its output is objective.)
- **Qualitative interview** before code: expert thinks aloud. Ask: how do you decide? strong signal phrases? when ambiguous? multi-team tickets? escalation signs? Record. Show 5–10 examples, listen for **decision criteria, confidence levels, edge cases**. Moderation example → "context matters: patterns get flagged" → Signature needs user history. Feed interview transcript to an LLM to define broader rules for synthetic data.
- **Example correction**: run baseline on 50, expert reviews, only spends time on mistakes/borderline; ask them to **write the correct answer**. Store `reasoning` metadata (not part of Signature) for metric/instruction design.
- Impossible-to-label cases → document ambiguity (`department="N/A"`, notes "follow-up question needed"). Careful putting them in training unless you want a specific "unsure" label.
- **Gold standard vs fool's gold**: 50–100 trusted expert examples. Story: video-game clip labeling ($400, thousands of technically-correct labels) was useless to stakeholders because "obvious vs non-obvious" was never defined with them. Technically correct ≠ correct for users.

## 3. Third-party datasets
- Uses: prototyping, transfer learning, benchmarking. Sources: DSPy built-ins (HotPotQA, GSM8K), Hugging Face (`load_dataset`), Kaggle (CSV), papers, GitHub.
- Built-ins good for testing new optimizers, rarely for production.
- Transfer: optimize on public sample (100–500), add 50–100 domain examples, re-optimize starting from the optimized program (`student=optimized`). Result: public 78%, custom 81%, **combined 87%**.
- `dspy.MIPROv2(metric=..., auto="light")`, `dspy.BootstrapFewShot(metric=..., max_bootstrapped_demos=8)` appear here.
- Large datasets: optimize on sample, evaluate on full; prefer sample-efficient GEPA. Check licenses.
- Kaggle: competition data is adversarial; not for niche/production.

## 4. Synthetic bootstrapping
- Real task examples are rare online (even invoice extraction). Use an LM program to generate from seeds; that program may itself need optimizing.
- **Model distillation**: strong model generates outputs for inputs → train cheap student. `dspy.Predict(Sig, n=15)` → `response.completions.<field>` gives 15 samples in one call. (Alpaca: 52K examples for $500.)
- **Data enrichment**: have real outputs, reverse-engineer inputs with an inverse Signature (joke → topic). Keep the valuable field real, synthesize the cheap one.
- **Synthetic de-identification**: `SynthesizeTicket(original_ticket → synthetic_ticket)` with fake names/emails/IDs, keep label. Not formal differential privacy; review afterward; legal advice for HIPAA/GDPR. (Note: book's sample output kept the account number — review catches that.)

## Decision table (Table 4-2)
| Situation | Strategy | Size |
|---|---|---|
| No data | error analysis + manual review | 10–20 |
| Expert available | expert labels → judge → optimize with judge | 50–100 |
| Outputs, no labels | enrichment + manual correction | 10–50 |
| Sensitive data | synthetic de-identification | same as real |
| Want cheap model | distillation teacher→student | 50–200 |
| Known task prototype | third-party | 100–1,000 |
| Production | third-party + custom, combined | 500–1,000 |

Principles: start small · quality > quantity (50 expert > 500 noisy) · iterate (dataset grows with product) · use judges · synthesize.

## For ShopEasy
- We have no real users → synthetic bootstrapping of customer utterances/conversations from the seeded SQLite shop + error analysis on our own runs. Play "domain expert" ourselves (support-manager persona interview → rules for data generation).
- Keep `notes`/`reasoning` columns for GEPA feedback; pred_/gold_ naming; fixed versioned dataset files; stratified split by intent/category.
