# Ch 9 — CI/CD for LLM Agents (notes)

Source: `docs/evals-book/chapters/ch09.md`. Figures: 9-1 CI/CD pipeline (golden tests + judge evals in parallel → deploy gate → production monitors sample traffic → new failure modes back into the golden set); 9-2 continuous improvement flywheel. **Core chapter for "monitoring + real optimization with realtime data".**

Motivation: GPT-4 March→June 2023 prime-number accuracy 84% → 51% behind the same `gpt-4` endpoint (L. Chen et al. 2024). A nightly regression suite would have caught it.

| Role | What | Example |
|---|---|---|
| **CI = unit tests for known unknowns** | guard known failure modes before deploy | fixed "Location Ambiguity" bug doesn't come back after a prompt edit |
| **CD = online monitoring for unknown unknowns** | track live traffic, surface new failure modes | "West Berkeley" vs nonexistent "Berkeley West" spike caught early |

LLM vs traditional ML CI/CD (Table 9-2): few labeled examples curated around failure modes; core logic in prompts + foundation model; failure modes = prompt sensitivity, **silent provider updates**, hallucinations, **judge drift**, multi-step reasoning errors; quality subjective/multidimensional → custom evaluators on sampled production traffic; nondeterminism → **CI must tolerate variation or run multiple times** (fn1: mark LLM tests flaky and rerun).

## CI: golden dataset
- Hand-curated inputs + reference outputs (from ch3 labeling / ch4 agreement). Run all on each change (prompt tweak, model swap, new tool) with ch5 evaluators. "Assertion-based unit tests" (Applied LLMs guide): real production inputs + a few criteria each.
- **Pin the judge model version in CI.**
- Content: core features; **past critical failures (regression tests)**; edge cases from error analysis; examples that **exercise each component/path** (specific tool calls, RAG, prompt branches).
- Size: **start 20–50; mature 100–200.** Not a random production sample — purpose-built. **Add an example only when a new failure mode is confirmed** (error analysis or monitoring), not because data exists; bloated suites are slow/expensive. Every example = a behavior to preserve.
- Reference-based; any failing check fails the build (Table 9-3: tone judge vs human-verified output; tool-arg schema validator; recipient address exists in client DB).
- Maintenance: add new failures; **audit and retire stale examples** that no longer exercise live code paths.
- Mistakes:
  - **CI pass rate ≠ production quality** (it's a smoke test: fail = definitely broken; pass = nothing known broke).
  - ⚠ **Leakage**: golden examples copied into agent few-shot or judge prompts → keep golden set separate; **automate a check that diffs golden inputs against prompt content on every commit**. (Relevant: GEPA/optimizer demos must never contain golden/test items.)

## Revisiting prompts when models improve
- New model → don't just run CI unchanged; old workaround instructions may be dead weight.
- Upgrade process: 1 run CI; 2 for passing prompts **remove the most prescriptive instructions** and rerun, keep simpler if equal/better; 3 for failing, genuine regression or just a format change your evaluators are sensitive to?; 4 **rerun error analysis on the new model's outputs** (new failure modes).
- Voiceflow intent classifier: newer GPT-3.5 = −10 pts same prompt; recovered by rewording ("descriptions and intents" → "and actions"), one worked example at the top, a sentence saying the task is important.
- Oct 2024 `gpt-4o` alias swap broke function calling (tool calls as plain text); pinned versions unaffected.
- **Pin exact model versions in agent and judges; treat a model upgrade as a code change through CI.** Model version lifecycle policy: max version age (e.g., 6 months after a newer exists). If CI metrics shift with no change on your side → provider drift; rerun golden set on the pinned version to confirm.

## CD and online monitoring
**Observability** — per request (or sample) log: input + metadata (user/session IDs, flags); all LLM calls (prompts, responses, reasoning); all tool calls (names, args, responses, errors); retrieved docs; final output; **user feedback** (thumbs, edits, follow-ups); evaluator outputs. Organize as **traces / spans / sessions**. Tools: LangSmith, Arize Phoenix, W&B Weave, OpenTelemetry. **Review a sample of production traces daily.**

**Automated evaluators in production** — typically **5–7 evaluators** (code + judges), one per known failure mode. Judges are slow/expensive → **sample 1–5% of traffic, asynchronously after the request**. Per failure mode: **corrected success rate (Rogan–Gladen) + 95% bootstrap CI** (adjusts for judge TPR/TNR). Recipe: sample 1% daily → run judges → CI per mode → **dashboard + alert when a CI crosses a threshold**.

**Guardrails** (in the critical path, before the user sees output):
- Must be **fast + very low false positive rate** → generally **not LLM judges** (2–3 s latency). Use regex, JSON schema validation, block/allowlists, length/format checks, light parsers (`sqlparse`, `ast.parse`).
- Pattern: fast check on every output → **log when it fires** → safe fallback. Code: `pii_guardrail` (SSN/credit-card regex) + `log_guardrail_trip`.
- ⚠ A guardrail that fires on valid outputs is worse than none: **test on passing production traces, FP rate < 1% before deploying.**
- Baseline categories: PII in output, output schema validation, toxicity/safety classifier, prompt injection detection on input. Two layers: **inter-step checks** (tool args, intermediate context) + **output checks** (final response).
- **Non-negotiable thresholds first** (safety/correctness, never relaxed: PII block), then tunable quality preferences (verbosity).
- On trigger: (1) reject + safe fallback message, (2) **retry** (nondeterminism often fixes it), (3) fall back to simpler model/logic path. E.g., invalid SQL → retry once → ask user to rephrase.

**Judge drift** — provider updates the judge model (aliases) and/or team criteria drift (ch4). Practices: **pin versions in CI and prod**; **revalidate every few weeks** (fresh human labels on recent production traces → recompute TPR/TNR → if below threshold, update prompt/examples, validate, redeploy); **full revalidation after any judge model change**.

## Continuous improvement flywheel (Fig 9-2)
Deploy with monitoring → detect in production → diagnose (error analysis) → improve agent + update evaluators → verify in CI → redeploy.
Worked cycle: new feature passes CI → a week later monitoring shows "Location Ambiguity" spike + product metrics (shorter sessions, lower task completion in some neighborhoods) → pull flagged traces, error analysis → new failure mode "Directional Location Qualifier Errors" → **add 5–10 examples to golden set** + new **code evaluator** (location string ∈ known neighborhoods) → fix prompt (list valid names) → CI → redeploy → dashboard shows drop.

## Pitfalls
- Stale golden datasets.
- **Conflicting metrics** (conciseness vs accuracy): prioritize explicitly (safety first), decide conflict handling in advance.
- **Disconnected AI and product metrics**: drop in satisfaction/task completion may be AI or UX; if AI, define a new failure mode + evaluator.
- **Only automated monitoring**: judges miss subtle failures → **also review random (not only flagged) production traces**. Engagement drops but evaluator metrics flat → undetected issue.
