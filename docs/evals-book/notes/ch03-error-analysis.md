# Ch 3 — Error Analysis (notes)

Source: `docs/evals-book/chapters/ch03.md`. Running example from here on: **real estate CRM assistant** (agentic: search listings, market analysis, draft/send emails, check calendars; multi-step requests). Figures: 3-1 Anthropic's eval cycle; 3-2 the Analyze loop (below).

## Analyze loop (Fig 3-2)
Create trace dataset (synthetic, real, or both) → **read + open code** traces → **axial code** (cluster open codes into a failure taxonomy) → **recode** traces with the refined failure modes → repeat "until no new failure modes and no change in recoding" → output: **set of failure modes, ~100 annotated pass/fail examples for each**.

## Terms
- *Query* = raw input (from a human, a pipeline, a scheduled job, another system).
- *Trace* = complete ordered record from first model response to final output: every LLM message, tool call, tool return, final response.
- **Evaluate traces, not individual steps**: a step can look fine yet lead to a wrong end; full trace shows where the problem *originates* vs later symptoms.
- Nondeterminism: one trace = one execution path. **If a failure looks intermittent, rerun the same query several times** to get its rate.

## Starting dataset
- Size: ~**100 traces** to start; real stop signal = **saturation** (new traces stop surfacing new failure categories; e.g., last 20 of 60 all in known modes).
- **From production logs (preferred)**: sample across features/input types; random for small sets, **cluster** (embeddings/keywords) for large; **oversample bad experiences**: thumbs-down, **repeated rephrasing of the same request**, sessions ending with the user switching channel (→ for us: hang-ups, transfers to a human, repeated questions); ask domain experts which queries are hardest.
- **From synthetic queries** (when no traces):
  - ✗ "Generate 50 queries for X" → generic, repetitive, same capability.
  - ✓ **Dimensions → tuples → queries** (layer of indirection forces diversity):
    1. Define ≥3 **dimensions** (axes of variation) chosen **where the app is likely to fail**: e.g., *Feature* (task), *Persona*, *Scenario type* (well-specified / ambiguous / out-of-scope). Find them by talking to PMs, reading feedback, **using the app yourself**, watching a few users fail.
    2. **Hand-write ~20 tuples** to learn the space; then LLM generates more tuples ("avoid duplicates, vary values").
    3. Separate prompt per tuple → one natural-language query (with an example query in the prompt).
    4. Sample, generate, **filter aggressively** (throw out awkward/off-target) until ~100 diverse, realistic queries. Alternative: 10–20 deeply crafted queries enriched over time.
  - Before running: **write down predictions** per query (what the system will do, where it'll fail) → comparing vs reality surfaces hidden assumptions.
  - Run end-to-end, export **full traces** (all LLM steps, tool calls, inputs, outputs); spreadsheet one row per trace is fine.

## Open coding (read + free-form notes)
- From qualitative research / grounded theory. Let categories **emerge**; don't impose a list.
- Take the **user's perspective**: good experience? request addressed? Note what feels wrong; don't diagnose or fix yet.
- **Record the first (most upstream) failure** per trace: downstream issues are usually cascades; fixing the first often fixes the chain.
- Notes: short, lowercase, enough context for a teammate (Table 3-1 examples: dropped constraint in SQL; proposed a blocked calendar slot "treated tool result as advisory"; tone wrong for persona; **hallucinated details contradicting retrieved data**; wrong recipient from earlier in history; ambiguous city resolved silently, no clarifying question; **confident answer with no grounding tool call**; **tool error ignored → fabricated results**; too long vs "quick"; **irreversible action (send) when only asked to draft**).
- Add a 4th column: holistic **binary acceptable/unacceptable** (forces sharper thinking).
- When stuck: use known failure types as **lenses** (hallucination; for customer service: **responses that contradict company policy**), don't force-fit.
- Stop open coding when **≥20 problematic traces labeled** and new modes stop appearing.
- **Never use an LLM for open coding** (needs your taste/judgment).

## Axial coding (cluster into a taxonomy)
- Group similar notes into higher-order categories (e.g., *violation of user constraints*).
- **Split when root causes/fixes differ**: hallucinated listing metadata ≠ hallucinated user actions.
- LLM may *propose* groupings from your notes + traces ("do not invent new failure types; only cluster what is present"), but **review**: rename, merge, split.
- ⚠ **Never let an LLM generate the taxonomy from scratch**: strong priors to generic categories (hallucination, instruction following, tone), weak on app-specific ones → months of infra on the wrong taxonomy.
- Output: distinct failure modes + representative examples for each.

## Labeling with structured failure modes
- One column per failure mode, 1/0 per trace (Table 3-2). LLM may assign labels from open codes → **review its assignments**.
- **Prevalence** = count / total traces → where to focus. Slice by dimension (pandas/pivot).
- Adjust definitions as edge cases appear.

## Iteration
- 2–3 rounds typical; **two serious rounds ≈ saturation**. Merge (not reliably distinguishable), split (different root causes), clarify definitions. New modes appear in round 2 (e.g., *location ambiguity errors*).
- **Return periodically with fresh data** (after fixes, more users, new behavior) — value comes from what the system does *now*.
- Sidebar, exhaustive labeling: first-failure labels undercount late-trace failures (e.g., tone after a constraint miss). **To measure a fix, re-annotate all instances of that specific failure mode** (only the ones you're fixing/tracking).

## Pitfalls
1. Non-representative test data → no failures or the wrong ones.
2. Skipping open coding; using generic vendor/off-the-shelf metrics (hallucination, verbosity) instead of app-specific ones.
3. **Likert scales** without detailed rubric → noise, low agreement. Use **binary** decisions per failure mode.
4. Freezing the schema too early.
5. Excluding domain experts; outsourcing to non-experts → superficial labels. Make tools easy for experts.

## Outputs of Analyze
(1) traces with free-form notes, (2) **failure taxonomy** (the most important output: shared vocabulary driving Measure + Improve), (3) initial counts per failure mode.
