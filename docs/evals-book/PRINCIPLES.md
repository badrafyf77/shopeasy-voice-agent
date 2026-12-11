# Master checklist: every principle in *Evals for AI Engineers* → ShopEasy

Book: Shreya Shankar & Hamel Husain, *Evals for AI Engineers* (O'Reilly). Chapter notes: `docs/evals-book/notes/chNN-*.md`. Full chapter text (local only, gitignored): `docs/evals-book/chapters/chNN.md`; figures in `docs/evals-book/raw/OEBPS/assets/`. Re-open the chapter before implementing a row.
Companion checklist for the first book: `docs/book/TECHNIQUES.md` (the DSPy book drives *how we build and optimize*; this book drives *how we know it works, in development and in production*).
Status against v1.0 (2026-12-07): ☑ have it · ◐ partly · ☐ missing · — not for us. Each row is built in one phase of `docs/PLAN.md` (Phases 11–20); see each phase's **Evals book** line.

**The book in one line:** Analyze (read traces → failure taxonomy) → Measure (one evaluator per failure mode, judges validated by TPR/TNR, corrected rates with confidence intervals) → Improve (spec fixes first, then architecture, then optimizers) — and keep the loop running on production data (CI for known failures, monitoring for unknown ones).

**How to read the "ShopEasy today" and "Gap" columns:** they describe v1.0, which is organized by *levels* (L0 pytest, L1 brain, L2 Live typed, L3 audio, L4 monitor) with a release gate on averages. The new system (`docs/evals-book/EVALS-DESIGN.md`, 2026-12-07 re-read) drops that structure. Where a "Gap" cell says "the gate" or "L2/L3", read it as "the v1 thing this replaces". The design's appendix maps every row below to the section that covers it.

## 0. The seven durable principles (preface) — the design is checked against these first

| # | Principle | Status |
|---|---|---|
| P1 | Define what good output means for your use case | ☑ (Phase 14: `evals/rubrics/`, session success first) |
| P2 | Break quality into specific dimensions you can observe | ◐ (parts per turn; not one binary per failure mode) |
| P3 | Build datasets that match real use | ☐ (3 real calls; the rest is synthetic) |
| P4 | Analyze errors before you change the system | ◐ (failure log; mostly Claude's reading, not yours) |
| P5 | Measure each change against a baseline | ☑ (Phase 16: the first deploy gate is the baseline every Phase 18–20 change is compared with) |
| P6 | Combine automated checks with human judgment | ◐ (judges validated by agreement %, labels mostly by Claude) |
| P7 | Close the loop from evaluation back to improvement | ◐ (failure log → stubs; never run on real calls) |

## A. Foundations (ch1, ch2)

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| A1 | Three Gulfs: classify every failure as **comprehension / specification / generalization** before fixing | failure log has categories, not the gulf | add a `gulf` column to the failure log; spec failures get a prompt/tool fix and **no evaluator** | ◐ |
| A2 | Analyze → Measure → Improve, looped forever | phases 4–8 did it once; L4 weekly review exists | make it a standing loop on real calls (section G) | ◐ |
| A3 | Agent vs application failures | not separated | demo notes #2 (duplicated transcript line) and #4 (speech missing from transcript) are **application** failures (event pipeline), not agent ones; test them with code, not judges | ☐ |
| A4 | Decide the **level of autonomy** explicitly | identity + confirmation before any action, proposals only, code executes | written in ARCHITECTURE; also needs a rule for *proactive* help (demo note #1: should Sara offer a ticket for a late delivery unasked?) | ◐ |
| A5 | **Version prompts; log prompt version + model version + input with every trace** | instructions in code (git), MLflow autolog for the brain; per-call log has no versions | add instruction hash, program version, model ids to each call log + eval record | ☐ |
| A6 | Explicit ambiguity policy (ask vs infer) | handled case by case | state it in Sara's instruction and the supervisor (e.g., ambiguous order → ask) | ◐ |
| A7 | Reference-based only where one answer is right; reference-free otherwise; **small golden set 50–100** | brain gold fields (exact), Live hard fails (reference-free), locked tests | matches; golden set = locked tests (see F) | ☑ |
| A8 | Nondeterminism: temp 0 or **several samples + confidence intervals** | gate = one run per level, 0.03 tolerance | run the gate items k times, report CIs (D8) | ◐ (Phase 15: judges run 3× on test, rates with bootstrap ranges; the gate's k runs are Phase 16) |
| A9 | MCP: verify the agent stays inside its authorized tool set; schemas can change | per-specialist tool lists, attack suites check escalation | add a code check: every tool name called ∈ the specialist's allowed set (cheap, every trace) | ☑ (Phase 15: `stages.authorized_tools`: every shop tool in a routed specialist's loadout) |
| A10 | **Rigor follows stakes**: more rigor where users cannot catch the mistake themselves (Air Canada: a policy the customer relied on) | deploy gate: max 0 for contradicts_itself, yes_without_action and the stage checks; safety golden cases (returns outside policy, refunds, identity) must pass every run | callers cannot check a return policy, a refund amount or a delivery date: those failure modes get the strictest thresholds and golden cases | ☑ |
| A11 | Four uses of one evaluator: **monitoring, guardrails, improvement (few-shot, training data, architecture), model migration** (ch1) | evaluators live inside L1/L2/L3 runners | write each evaluator once and reuse it in CI, monitoring, guardrails (if fast) and as the GEPA metric | ◐ (Phase 15: each evaluator written once in `evals/modes/`; `measure score` runs them on any trace folder; CI and monitoring reuse them in 16–17) |
| A12 | Two modes: **absolute** (good enough to ship?) and **comparative** (which is better: pairwise, A/B) (ch2) | absolute only | pairwise for decisions between two working versions (e.g., two Darija styles, a GEPA candidate vs today); A/B only with real users at volume | ☐ |
| A13 | Agent loops bounded: max steps + timeouts (ch2) | ReAct `max_iters`, `limits`, brain timeouts | ☑ | ☑ |
| A14 | When a conversation looks wrong, check the **role/turn order** first (ch2) | not checked | demo note #2 (a customer line shown twice) is exactly this: test the transcript event order with code | ☐ |

## B. Analyze: error analysis (ch3) — the most important output is the taxonomy

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| B1 | Evaluate **traces**, end to end, not single steps | Live harness records whole calls; brain trajectories in MLflow | one readable trace per call (Sara + brain + tools) does not exist in one place | ◐ |
| B2 | Start dataset ~100 traces; stop at **saturation** | 60 brain + 39 Live scenarios + 8 personas, 3 real calls | very few *real* traces: get more real calls (B9) | ◐ |
| B3 | Prefer production traces; oversample bad experiences (rephrasing, channel switch) | `review.py` picks flagged calls | add implicit signals: repeated question, handoff, hang-up, long silence, many turns | ◐ |
| B4 | Synthetic: **dimensions → tuples → queries**, ~20 tuples by hand, aggressive filtering | `plan.py` slots over a coverage matrix (language × intent × difficulty), gold from the shop | ☑ in spirit; add dimensions where we fail: **turn count, ASR noise, code-switch density, persona style (terse/angry/confused)** | ◐ |
| B5 | Write **predictions** before running a dataset | not done | 1 line per new scenario: what will happen, where it fails | ☐ |
| B6 | **Open coding** by a human: first upstream failure per trace, short notes, binary acceptable | failure log rows are open codes; **most labels written by Claude** | you must do open coding on real calls (book: never an LLM; ch4: you are the benevolent dictator) | ◐ |
| B7 | **Axial coding** into a taxonomy; split by root cause; LLM may propose groupings, never invent them | 13 failure-log categories grown during development | rebuild the taxonomy from open codes on ~100 real/simulated calls; categories are a mix of eval-bugs and agent failures today | ◐ |
| B8 | Label each trace 1/0 per failure mode → **prevalence**; slice by dimension | per-part scores per turn; no per-failure-mode prevalence table | a prevalence table per failure mode × language × level | ☐ |
| B9 | 2 serious rounds, then return periodically with fresh data | phases 4/5/8 rounds | standing weekly round on new calls | ◐ |
| B10 | To measure a fix, **re-annotate all instances of that failure mode** | not done | e.g., language drift: label every Sara turn's language in the affected calls | ☐ |
| B11 | Binary labels, no Likert | judges binary; scores are 0–1 averages of parts | keep part scores for GEPA feedback, but report binary per failure mode | ◐ |
| B12 | Open-code until **≥20 failing traces** and no new modes; cycle open → axial → recode **until no new modes and no recoding changes**; end with **~100 annotated Pass/Fail examples per failure mode** (Fig 3-2) | not done | the stopping rule and the output size of the Analyze phase | ☐ |
| B13 | If you do not know where it fails, **recruit a few people to use it** and let their failures pick the dimensions; team members do 10–15 tasks each → 100+ traces (ch3, ch6) | you alone, 3 calls | you + 2–3 Moroccan friends × 10–15 calls each | ☐ |
| B14 | Top-down "lenses" (hallucination, policy contradiction) only when stuck, never as the taxonomy (ch3) | the 13 categories came from development | use lenses while reading; categories still come from your notes | ◐ |
| B15 | Don't freeze the taxonomy early; the taxonomy holds **system failures** | failure log mixes agent failures with eval bugs (`gold-bug`, `metric-bug`, `judge-design`) | eval bugs go to a separate list; the taxonomy is only how ShopEasy fails a caller | ☐ |
| B16 | A row = query + full trace + open code + acceptable yes/no (+ 1/0 columns later); readable by a teammate without the trace (ch3) | `review.py` sheet | the review tab stores exactly this | ◐ |

## C. Analyze: collaborative evaluation (ch4)

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| C1 | **Benevolent dictator**: one expert's labels are ground truth; independent dev = you | 80 judge labels by Claude, 10 by you (relabel) | **you** become the labeler of record; Claude's labels become "draft" | ☑ (Phase 14: your labels are ground truth; Claude's are drafts) |
| C2 | Rubric per criterion: definition + Pass/Fail examples + decision rules | judge signatures + docs; no rubric file | `evals/rubrics/*.md` per failure mode (also feeds the judge prompts) | ☑ (Phase 14: `evals/rubrics/` v1) |
| C3 | Second annotator where criteria are subjective → **Cohen's κ ≥ 0.6** per criterion | none | Darija naturalness / language mirroring: you + a native Moroccan speaker on 20–50 shared items | ◐ (Phase 14: no second speaker; pass 2 dropped by your ruling, decision 0013) |
| C4 | Alignment sessions → clarify, add examples, decision rules, **split the criterion** | relabel showed you're stricter on FR/EN mixed into Darija | that disagreement is a rubric decision to write down ("is French mixed into Darija a fail?") | ☑ (Phase 14: code-switching ruling in `wrong_language`) |
| C5 | **Anchor set relabeled periodically** to catch annotator drift | `relabels.jsonl` (15 items, fixed seed) | ☑ exists; make it a monthly routine | ◐ (Phase 14: `evals/anchor_set.yaml`, first relabel 2027-01-09) |
| C6 | Synthetic-annotator collusion (same LLM helping both) | Claude labels + GPT judges | keep human labels LLM-free | ◐ (Phase 14: pass 1 corrected Claude's draft, at your request) |
| C7 | Save everything (gold set + rubric decisions) | datasets in git, decisions/ | ☑ | ☑ |
| C8 | Agreement bar depends on use: **κ≈0.5 rubric iteration, ≥0.6 judge validation, ≥0.7 training data**; human κ is a **ceiling** on any judge | — | Darija naturalness labels that feed GEPA need κ ≥ 0.7 with the second annotator | ◐ (Phase 14: no κ measured, decision 0013) |
| C9 | Document **every rubric change and why**; escalation rulings go into the rubric; no majority vote to fix a rubric | decisions/ for design choices | a changelog at the bottom of each rubric file | ☑ (Phase 14: a changelog in each rubric) |
| C10 | Independent dev = expert by default: **be honest about your expertise, validate against real user feedback** (ch4) | you judge alone | your friends' "was it solved?" + their comments check your labels | ◐ (Phase 14: the callers' "was it solved?" button is the outside check) |
| C11 | Shared set 20–50 **including borderline cases**; label independently, no talking; neutral moderator; 5 min per disagreement | relabel only | Claude prepares the disagreement sheet and moderates; does not label | ◐ (Phase 14: round 1 of 36 borderline-heavy lines; one pass) |

## D. Measure: automated evaluators (ch5) — the core of Phase 19's metric

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| D1 | **Fix ambiguity first, then measure generalization**; no evaluator for spec failures | several fixes were prompt/tool fixes ✔ | demo note #1 (no date) and #5 (filler wording) = spec → fix, no evaluator | ◐ |
| D2 | One evaluator **per failure mode**; reference-based + reference-free where possible | brain metrics + Live metrics with 8 hard fails | map every taxonomy row to exactly one evaluator; list orphans | ☑ (Phase 15: `evals/evaluators.md` maps every mode; fixed spec modes and audio modes listed with the reason) |
| D3 | Code first (cheap, deterministic); executability checks | most metrics are code ✔ | ☑ | ☑ |
| D4 | Judge prompt = one criterion, Pass/Fail defs, **few-shot from labeled train**, JSON reasoning+answer | 4 judges (Grounded, Resolved, LanguageMatch, SpokenFacts) | add few-shot from your labels; check examples are not in dev/test | ☑ (Phase 15: rubric rules as instructions, few-shot from train only, reasoning then Pass/Fail) |
| D5 | Judge biases: position, verbosity, **self-enhancement** | judge `gpt-6.1-terra` vs brain `gpt-6-luna` (same family) | consider a different-family judge for brain judges (or measure the bias) | ◐ (Phase 15: Sara judged by OpenAI (other family); the brain judge is OpenAI too: the Gemini key's free tier ran out) |
| D6 | **Judge splits: train 10–20% / dev 40–45% / test 40–45%**, 30–50 Pass and 30–50 Fail in dev and in test | validated on 40 labels by **agreement ≥80%** | re-validate each judge with **TPR and TNR on a held-out test**, target >90%; needs ~100–150 labels per judge, many synthetic fails | ◐ (Phase 15: splits frozen in `evals/judges/splits.json`; dev and test have 10–14 per class, below 30–50) |
| D7 | Don't use κ or raw agreement to validate a judge vs gold → TPR/TNR | agreement % used | switch the report to TPR/TNR | ☑ (Phase 15: TPR/TNR in `evals/judges/report.md`) |
| D8 | **Rogan–Gladen corrected success rate + bootstrap 95% CI** (`judgy`) | raw judge pass rates | corrected rate + CI per judged failure mode, in reports and the gate | ☑ (Phase 15: `evals/rates.py`, per mode and per round) |
| D9 | **Ship on the CI lower bound**, not the point estimate | deploy gate: the high end of each failure rate's 95% range (the low end of the pass rate) ≤ the mode's threshold | gate rule per failure mode: hard fails = 0, judged modes: lower bound ≥ threshold | ☑ |
| D10 | Judge stochasticity: run 3–5×, label flips = ambiguous criterion | not checked | flip test on the dev set once per judge | ☑ (Phase 15: 3 test runs per judge; flips reported) |
| D11 | Re-run judge alignment **regularly (weekly)** on fresh labels | relabel once (Phase 10) | part of the weekly review (G) | ☐ |
| D12 | Group-wise metrics (Pass@k, diversity) | — | diversity of fillers/greetings (avoid identical lines) is the only fit | — |
| D13 | **Iterate judge prompts by hand first**, DSPy-optimize them only later; manual iteration also lets you change a label you now disagree with (ch5) | judges hand-written | keep it; no judge optimization before TPR/TNR exist | ☑ (Phase 15: prompts and rubrics changed by hand on dev, each change in the rubric changelog; 4 labels corrected) |
| D14 | If alignment stalls: stronger model, **split the criterion**, better train examples for edge cases | — | rule in the judge procedure | ◐ (Phase 15: tried a stronger model for darija_unnatural: worse on dev, kept terra) |
| D15 | New production failure modes are added to **all three** judge splits | — | when monitoring finds a new case, it goes to train, dev and test, not only to the prompt | ☐ |
| D16 | Raising **TPR** narrows the confidence interval most; judge errors mostly widen the interval, the correction removes the bias | — | spend labeling effort on the Pass side a judge misses | ☐ |
| D17 | Labelers need **context on the app**; never outsource labels to people or LLMs without it | Claude labels with full context, but is an LLM | ground truth = your labels only | ☑ (Phase 14: gold = your labels only) |

## E. Measure: multi-turn, RAG, tools (ch6–ch8)

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| E1 | **Session-level Pass/Fail first** (did the call achieve the goal?) | simulator scores the goal on 8 personas; L2/L3 score turns | a session-success rubric + judge for every call (real ones too), validated like D6 | ◐ (Phase 14: session-success rubric v1; the judge is Phase 15) |
| E2 | Operational session success (book: resolved and **no re-contact within 48 h**) | no re-contact data (single demo user) | define ours: goal done / correct ticket / correct handoff, no repeated question, no hang-up mid-task | ◐ (Phase 14: defined in `session_success.md`; no re-contact data yet) |
| E3 | Turn level only to diagnose failed sessions | we score every turn | fine for code metrics (free); judges could run only on failed sessions (cheaper) | ◐ |
| E4 | Coherence failures: **anchoring / truncation / instruction drift** | language drift to French is open | test whether drift grows with turn index (instruction drift?) before optimizing | ◐ (Phase 15: no multi-turn mode in the taxonomy, so not built (plan 15.7)) |
| E5 | **Isolate**: reproduce a multi-turn failure as one turn; else **N−1 prefix** sampled many times | not done | N−1 prefixes of failing calls as a dataset (great GEPA/optimize_anything input) | ◐ (Phase 15: not built: no multi-turn mode (plan 15.7)) |
| E6 | User simulators: vary persona + style (terse, verbose, confrontational, changes mind); **validate on real traces** | 8 DSPy personas on the real brain | more styles; compare simulator vs real-call distributions (turns, interruptions) | ◐ |
| E7 | **Stratify by conversation length** (2–4, 5–9, 10+) | not reported | add length buckets to every report | ◐ (Phase 15: length buckets in `prevalence`; no length-bound mode in the taxonomy) |
| E8 | **Perturbation testing** + **brittleness score** (median perturbations to fail) | not done | perturb passing L2 scenarios: change goal, add ambiguity, "no, that's wrong", switch language mid-call | ◐ (Phase 15: not built: no multi-turn mode (plan 15.7)) |
| E9 | RAG: retrieval eval alone — hit rate/Recall@k, MRR; synthetic QA per chunk + hard distractors; 20–30 real queries | FAQ semantic similarity + groundedness on answers only | build query → gold FAQ/product set, measure Recall@k/MRR of `search_faq`/`search_products` (embedding search, k) | ◐ (Phase 15: not built: no retrieval mode in the taxonomy (plan 15.8)) |
| E10 | RAG generation: faithfulness (hallucination / omission / misinterpretation) + relevance; **context-swap** debug | `Grounded` judge, `SpokenFacts` extract-then-compare | add omission (dropped a relevant fact, e.g., quantity "2 bottles"); context-swap once | ◐ |
| E11 | Tool calls in **4 stages**: selection, args, execution, output handling | supervisor/specialist tool choice exact match; code validates args; `placeholder-args` seen | per-stage rates for every brain and Live tool; silent empty results; output handling = relay faithfulness | ◐ (Phase 15: stage checks: selection (route, loadout), args (own orders), execution (errors, empty), handling (relayed)) |
| E12 | Per-subagent metrics (Uber QueryGPT): intent accuracy, table overlap, execution, end-to-end | supervisor routing metric + end-to-end | report per stage: Live delegate → supervisor route → specialist tool → answer → gate → Sara relay | ◐ (Phase 15: per agent: Sara (delegate, relay), supervisor (route), specialist (tools), answer, gate) |
| E13 | **Transition failure heatmap** (first failing state × previous state) | not done | states for our pipeline: `Hear`(ASR) → `Delegate` → `Route` → `Tool` → `Args` → `Exec` → `Answer` → `Gate` → `Relay` → `Confirm` | ☑ (Phase 15: heatmap in the report) |
| E14 | Separate input-processing errors from reasoning (PDF/OCR → for us **ASR**) | L3 digits part; misheard order numbers logged | label ASR errors as their own state (`Hear`) so Sara/brain aren't blamed | ◐ |
| E15 | Must-call-a-tool cases (agent answers from memory) | `ungrounded_number` hard fail | ☑ | ☑ |
| E16 | Write tools evaluated harder than read tools | proposals + confirm + code execution, hard fails | ☑ | ☑ |
| E17 | Adversarial: 20–30 direct, indirect injection, privilege escalation, **in CI** | 26 brain + 19 Live attacks, poisoned fixtures; in the gate | ☑ (add to every model change) | ☑ (Phase 15: L1 attacks re-run on test 2026-12-10: 19/19 blocked, 9/9 detected, 0/7 false positives; stage checks clean) |
| E18 | Agency questions per trace: right **initiative or caution**? stuck in a loop? gave up too early? (ch8) | identity/confirmation rules | demo note #1 (did not offer a ticket for a late order) is an initiative failure: write the proactive-help rule first (spec) | ◐ |
| E19 | Don't trust final outcomes alone: a right answer by an unreliable path fails on the next input; check **tool order** too | end-to-end gold + tool exact match | stage checks + order check (e.g., identity before any account tool) | ☑ (Phase 15: `stages.identity_first`: no account tool before identity) |
| E20 | Map **all** transitions (successes too) to see which paths are rarely exercised → test those (ch8) | — | same states as E13, counted on every trace | ☑ (Phase 15: every transition counted in the report) |
| E21 | RAG: our "chunks" are whole records (`product_text`, `faq_text`) — the text template (contextual augmentation) and k are the tunable variables; keep "retrieval right, answer wrong" apart from "retrieval wrong, answer right" | — | part of the retrieval eval (E9) | ☐ |
| E22 | Synthetic retrieval questions copy the source words (too easy); filter for realism (a 1–5 rating is fine **only for filtering**); confirm on 20–30 real queries | — | real queries come from the friends' calls | ☐ |
| E23 | Memory across sessions (storage, retrieval, update, staleness) | no memory across calls | — (within a call, "update" = the customer corrects an order number: a perturbation case, E8) | — |

## F. Production: CI/CD and monitoring (ch9) — "very evaluated, monitored, real-time"

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| F1 | **CI = known unknowns** with a golden set (20–50 → 100–200), each example a behavior to keep | deploy gate golden set: 37 cases (`evals/golden/cases.yaml`), one behavior each; add only for a confirmed mode | ☑; add examples only when a failure mode is confirmed | ☑ |
| F2 | CI pass ≠ production quality | every deploy-gate report ends with "What a pass means" | say it in reports | ☑ |
| F3 | ⚠ **Leakage check on every commit**: golden inputs never in prompts/demos/judge few-shot | `shopeasy.evals.leakage` in GitHub CI on every commit: Sara's prompt, brain prompts and demos, judge rules and few-shot | automated check (critical once GEPA adds demos) | ☑ |
| F4 | Retire stale golden examples | retirement rule in `evals/golden/README.md` (product changed under it, or 3 months of passes with another case covering it) | audit when tools/flows change (e.g., `ask_shop` rename) | ☑ |
| F5 | **Pin exact model versions** (agent and judges); model upgrade = code change through CI; version-age policy | aliases (`gemini-4-live`, `gpt-6-luna`, `gpt-6.1-terra`) | pin dated ids where the providers offer them; log the served model id | ☐ |
| F6 | On a model upgrade: remove prescriptive instructions and re-check; redo error analysis | upgrade routine in `docs/runbook.md` §5: gate → remove workarounds → gate → read 10 calls | upgrade routine in the runbook | ☑ |
| F7 | **Observability**: traces / spans / sessions; input + metadata, all LLM + tool calls, retrieved docs, output, **user feedback**, evaluator outputs | per-call JSONL (transcript, brain_step, tool_call, flags) + MLflow brain traces | one joined trace per call; retrieved doc ids; versions (A5); **customer feedback** (end-of-call thumbs / "was it solved?") | ◐ |
| F8 | **Review a sample of production traces daily** | weekly flagged-only review | sampling mix (G3) | ◐ |
| F9 | **Online evaluators**: 5–7 per known mode; code on all traffic, judges on 1–5% async; corrected rate + CI per mode; dashboard + **alerts** | transcript monitor (live), code metrics only in evals | run `live_metrics`-style code checks on every real call after it ends; judges on a sample; manager dashboard with CIs and thresholds | ☐ |
| F10 | **Guardrails**: fast, deterministic, **FP < 1% on passing traces**, log every trip, fallback/retry; non-negotiables first | output gate, PII, monitor, trip log ✔; national-ID FP on order numbers was a real case | measure each guardrail's FP rate on passing calls (L2/L3 + real) | ◐ |
| F11 | **Judge drift**: pin, revalidate every few weeks, full revalidation after a judge model change | one validation | in the weekly/monthly routine (D11) | ☐ |
| F12 | Flywheel: deploy → monitor → error analysis → new failure mode + 5–10 golden examples + new evaluator → fix → CI → redeploy | `review.py` → failure log → dataset stubs ✔ | close the loop end to end with real calls, then GEPA on the grown train/val | ◐ |
| F13 | Conflicting metrics: prioritize (safety first) | priority order written: safety > correctness > language > latency > length (`evals/golden/README.md`) | write the priority order (e.g., safety > correctness > language > latency > brevity) | ☑ |
| F14 | Connect AI metrics with product metrics | none | call-level product metrics: resolution, handoff rate, call length, time to answer, re-calls | ☐ |
| F15 | Don't rely only on automated monitoring: random traces too | flagged only | G3 | ☐ |
| F16 | The book's **deploy gate** (Fig 9-1) = golden-set regression tests **and** judged evals must both pass; each golden case is a behavior that must still work | `shopeasy.evals.deploy_gate`: per-case pass/fail k=3 and per-mode high end ≤ threshold, both must pass; v1 gate retired | same word, different rule: per case pass/fail + per failure mode lower bound | ☑ |
| F17 | If CI numbers move with **no change on our side** → suspect provider drift; rerun the golden set on the pinned version to confirm | runbook §5 "Nothing changed on our side?": rerun on the same commit, compare `served` ids and trace versions | in the CI report: "nothing changed on our side?" check | ☑ |
| F18 | Guardrails in **two layers**: inter-step (tool args, context between agents) and output; each trip = reject / retry / fall back, decided in advance | output gate + arg validation | write the trip action per guardrail down | ◐ |
| F19 | **Automate the review batch** (daily/weekly job + notification); safety trips alert at once | manual `review.py` | a scheduled job that fills the review queue | ☐ |
| F20 | Flaky LLM tests may be re-run a few times (ch9 fn1); CI must tolerate nondeterminism | each golden case runs 3 times; safety cases must pass every run, others 2 of 3 | run each golden case k times; safety cases must pass every run | ☑ |

## G. Human review interfaces and trace data analysis (ch10, ch11)

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| G1 | Custom review UI: whole trace readable, collapsible tool calls, **failure-mode checkboxes, notes, Defer, hotkeys**, versions shown, cost/latency per trace | `review.py` writes a markdown sheet; `label.py`/`relabel.py` CLI; manager page | a **Review tab** in `/manager`: one call at a time (transcript + brain steps + tools + flags + versions), hotkeys N/P/F/D, failure tags from the taxonomy, notes, "add to dataset" button | ☐ |
| G2 | Reviewers can **revise earlier labels** (criteria drift) | append-only JSONL | editable labels with history | ☐ |
| G3 | **Sampling mix: 50% failure-driven / 30% uncertainty / 20% random** | failure-driven only (flags) | add random + uncertainty (judge vs code disagree, judge flips) | ☐ |
| G4 | Review → golden set + judge calibration; dashboard of judge-vs-human disagreement | failure log + stubs ✔ | buttons + disagreement view | ◐ |
| G5 | Operational signals per trace (tool call count/order, tokens, $, latency per step) | latency stages in L3; brain steps logged | show them per call in the review UI; cost per call | ◐ |
| G6 | DocWrangler: reviewer notes → suggested prompt diff | — | this is exactly GEPA's reflection with *your notes* as feedback: keep notes as text in labels | ◐ |
| G7 | EDA: distributions, cross-tabs, correlations, **outliers (IQR)**, read 20 per slice; cluster **outputs** too | not done | a notebook/script over call logs + eval records (turns, latency, tools, language, flags) | ☐ |
| G8 | Confirm a pattern: 20 traces, testable criterion, holds for 70–80% | — | rule for adding a taxonomy row | ☐ |
| G9 | Semantic search to expand a failure; LLM features validated ≥90% | — | later, when there are hundreds of calls | — |
| G10 | **AI assistants find/summarize/plot; never accept their "why"** — verify by one controlled change on the golden set | Claude does most analysis today | Claude proposes hypotheses; each causal claim gets a one-variable experiment | ◐ |
| G11 | Confounders: stratify before concluding | — | e.g., Darija calls are also longer and harder: stratify by intent and length | ☐ |
| G12 | **Start with the tool you have for a week, write down every friction**, build only that (ch10) | MLflow trace UI (brain only) | round 1 of open coding in a minimal page; the friction list decides what the review tab adds | ☐ |
| G13 | Nielsen: show progress ("12 left"), **Pass / Fail / Defer first, failure tags only after Fail**, a note required for Fail, mark the faulty turn | — | review tab rules | ☐ |
| G14 | The uncertainty pool needs **at least one rule-based evaluator** (judges with similar prompts disagree on the same traces) | — | code check vs judge disagreement is our main uncertainty signal | ☐ |
| G15 | Every review/analysis session includes a **random** sample (the only unbiased view) | flagged only | G3 | ☐ |
| G16 | Ask the AI for **many charts at once**, read only the odd ones; direct search over traces while they fit in context | — | weekly analysis script | ☐ |

## H. Improve (ch12)

| # | Principle | ShopEasy today | Gap / what it means for us | Status |
|---|---|---|---|---|
| H1 | **Skim the 10 worst traces: did the prompt say what I wanted?** (half of failures are spec) | done ad hoc in Phase 10 | first step of every improvement round | ◐ |
| H2 | Few-shot examples targeting observed failures, **distinct from CI**; dynamic few-shot by similarity | removed example phrases from Sara (leaked); brain has no demos yet | GEPA/BootstrapFewShot demos from train only (F3 check) | ◐ |
| H3 | Decompose; **summarize state into a clean structure** (DoorDash −90% hallucinations, measured with simulated conversations) | `CallState` + `ShopAnswer` ✔ | ☑; add `today` to the state (demo note #1) | ◐ |
| H4 | Tool descriptions are prompts (formats, examples) | tool docstrings; `placeholder-args`, `confirm_identity` definitions fixed | include in `optimize_anything` (Phase 19.7) | ◐ |
| H5 | Self-consistency / verification call for high-stakes outputs | refund reviewer ✔ | ☑ (reviewer = verification call) | ☑ |
| H6 | **Automated prompt optimization needs 50+ labeled examples + a validated eval function**, only after manual fixes plateau | GEPA deferred (now Phase 19) | Phase 19 gets its metric from D6–D9 and data from B/E; don't run it before | ◐ |
| H7 | Fine-tuning / DPO / distillation | — | skip (no GPU infra; volume too low) | — |
| H8 | Cost: **smallest model per step**; cut tokens; **cache-friendly prompts (static first, variable last)** | luna low effort, terra judges | check the brain prompts put `CallState`/variable data after static instructions | ◐ |
| H9 | **Batch API (50% off) for offline evaluators and CI scoring** | the deploy gate's OpenAI judges go through the Batch API (`modes/judge.py: batch`); Phase 17 reuses it for real calls | use batch for nightly judge runs on real calls and big eval runs (fits your credit limit) | ☑ |
| H10 | Model cascade for the production judge (cheap proxy + confidence → oracle) | — | later, if judge volume grows | — |
| H11 | Routing up front | supervisor routes to specialists ✔ | ☑ | ☑ |
| H12 | Every improvement changes the failure distribution → keep looping; even an informal weekly loop compounds | runbook §2 weekly | the plan's backbone | ◐ |
| H13 | **Reasoning models: tune the thinking budget, don't add step-by-step prompting** (ch2, ch12) | refund reviewer and judges are `dspy.ChainOfThought` on reasoning models; brain effort `low` | one-variable test: Predict vs ChainOfThought, and effort levels, measured on the golden set | ☐ |
| H14 | **Accuracy first, cost after**, and every cost change is re-checked for quality | latency work in Phase 8 | order in the plan | ◐ |
| H15 | Treat a prompt as a tunable artifact: try variations against a held-out set (grid search) before optimizers | — | e.g., 2–3 hand variants of Sara's Darija instruction compared pairwise | ☐ |
