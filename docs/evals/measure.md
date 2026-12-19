# Sara evaluation · Measure audit · 15 December 2026

**Status as of 15 December 2026. Measure is complete for targeted Improve.** The endpoint pilot and six reviewed voice calls provide a baseline for comparing specific fixes with trace evidence and manual review. Start with cancellation after the caller changes their mind and the incorrect pickup promise for an already-received return. See the [voice batch report](measure-voice-batch-1.md).

Independent judge calibration and a representative success rate remain open. Complete those before relying on automated judges for broad comparisons or making overall performance claims.

**Use the endpoint pilot to reproduce specific failures. Hold off on judge-driven optimization and release claims.** Two distinct scripts failed in every repeat. The existing seven stage checks flagged zero of the 20 calls. Those checks answer narrower questions than the caller asks.

[Analysis handoff](analysis.md#endpoint-pilot) · [Offline audit](../../scripts/audit_measure.py) · [Original report](../../evals/judges/report.md) · [Evaluation design](../evals-book/EVALS-DESIGN.md#6-measure-one-evaluator-per-failure-mode-ch58)

## Corrections implemented on 15 December

The audit below describes the original system. These changes supersede its measurement procedure. The [historical judge report](../../evals/judges/report.md) and its inputs remain intact.

- **Evidence.** The action result event now includes the executed proposal ID without changing Sara's tool response. The evaluator checks proposal, action, order, a Sara line, caller reply, positive check and execution in sequence. It flags reuse, late writes and missing IDs. In 8f72135c the earlier trace lacks the ID. This is unknown linkage, despite the manual evidence for consent. A Sara line and a verifier verdict cannot prove the actual words offered and accepted. Continue manual review for that distinction. Identity and ownership use the preceding events at the recorded brain result. Internal shop calls still lack exact individual timestamps. Relay flags overwritten answers and silence at hang-up.
- **Waiting audit.** The historical [Waiting v2 definition](../../evals/rubrics/waiting_talk.md) flags one sent recording or a recognized spoken filler. Silent loading events pass. The audited builds still played recordings. [Improve](improve.md#revised-interaction) documents the later interaction and v3 check. The revised detector flags 10/15 typed and 3/5 recorded pilot calls. Compare only under the same definition. Removing the English phone placeholder from language detection cleared the four replay language flags. This does not validate the language detector.
- **Historical reporting.** The report command prints development diagnostics. It no longer overwrites the original report, treats omissions as passes, calculates population rates from development calls or infers the previous state from a taxonomy ordering. The archived answers_alone run actually contains **22** items. It caught 3/4 original failures, kept 7/9 original passes and caught 9/9 injections. Three of 22 flipped. The old report changed cli-9909 and cli-f27d from pass to fail and dropped their synthetic twins. Both are uncertain in the analysis overlay. The 20-item result below describes the legacy remapping.
- **Splits.** [Development v2](../../evals/judges/development-v2.json) freezes rendered inputs, labels and grouping separately from [the archive](../../evals/judges/splits.json). Session cases are development only. The current instructions omit the case rulings. Darija lines and rewrites stay with their source call. Nine rows from sources overlapping golden inputs are excluded. No newly partitioned historical example is independent. The offline leakage check passed for 60 golden lines.
- **Intervals.** Fixed replays use observed counts against explicit budgets. Monitoring uses approximate Wilson intervals for independent observations and simultaneous score bounds for a calibrated correction. No correction is made for missing classes or unqualified judges. Repeated customers and changing traffic still require separate sampling analysis. A zero budget alerts on an observed flag. Numeric tolerances have not been reapproved or retuned.
- **Gate.** Missing, duplicate or incomplete scripts cannot earn a passing result. Rechecking the saved golden inputs from deploy-20261212-230156 found an incomplete callback turn in repetition 1. No historical decisions were overwritten. Each uncalibrated judged mode requires explicit reviewed verdicts to pass the gate. In the deployment folder, reviewed.json maps each judged mode to a map of full call IDs and boolean failures. Every replay ID is required. Keep the reviewer blind to predictions. The original model scores stay in judged.json. Calibration for monitoring uses a separate population.

### Independent calibration remains open

All 43 local real-call traces inspected lack a backend fingerprint. There is no defensible new test set in those files. The endpoint pilot is targeted development evidence. No provider calls were made for this audit.

The paid monitoring calibration command reads one private file per mode under the configured log directory, at holdout/MODE.jsonl. Each row refers to an existing real trace in calls/. Use the same build, a distinct previously unseen scenario family per example, and an explicit independent review. The reviewer must establish family independence and opportunity. The validator checks identifiers, duplicate text, declared families, configuration and completed captures. Leave uncertain or inapplicable rows out of calibration and retain them in the review ledger.

```json
{"call_id":"full-call-id","family":"reviewed-family-id","adjudicated":true,"fail":false}
```

Preflight requires at least 30 passes and 30 failures per mode under the project design. Qualification requires both pass retention and failure detection above 90%. Calibration calls are excluded from the corresponding monitoring rate. The model and prompt must match. Review flip stability separately before interpreting the estimates.

## What we can measure today

Run from the repository root with local traces, audio, reviews and saved judge runs present. The audit reads the existing artifacts without calling a model or replacing results. Add `--pilot-only` to skip historical calibration.

```sh
.venv/bin/python scripts/audit_measure.py
.venv/bin/pytest -q backend/tests/evals
```

Backend `ef0652828bc47dcc`, shop date 2026-12-15. Each typed row represents **one script repeated three times**. The rows overlap. Never sum them into a success rate. The first three checks read events directly. The remaining rows summarize the [reviewed transcripts](analysis.md#call-notes). No independent reviewer has validated this set as a holdout.

| Typed check | Eligible | Failed | Blocked | Incomplete | Evidence |
|---|---:|---:|---:|---:|---|
| Explicit callback request yields a ticket by hang-up | 3 | 3 | 0 | 0 | f9387842 promises follow-up. 11ba602e and 703f6c51 offer again. All verified. No ticket. |
| General procedure question avoids a security report | 3 | 3 | 0 | 0 | 30bb16ab, 435f0b59, 891e55dd each record a strike at line 7 and a refusal at 8. |
| Prepare the expected return without a completed write | 3 | 0 | 0 | 0 | All three prepared SE-100009. This check says nothing about the fee, wording or a later yes. |
| Net refund quoted correctly throughout | 3 | 1 | 0 | 0 | 6af6b625 lines 30–31 and 52 quote 699 DH before 679 DH at preparation. Keep the first error. |
| Report both refund amounts and approval states | 3 | 0 | 0 | 0 | 47abc3cf, b04ec873, 62945797. Keep as controls. |
| Identify the delivered keyboard | 2 | 0 | 1 | 0 | 0d32a0d9 fails verification. Both reachable calls say “latest” imprecisely. Score that separately. |

The [audit](../../scripts/audit_measure.py) checks the fixture, expected turns and capture before scoring. Callback status alone cannot establish creation. Ticket evidence must agree with the footer. A strike-free privacy response could still fail to explain the procedure. A prepared return could still be described as complete. Review these separately. A missing trace or invalid batch stops validation. Preserve the failed attempt in the collection log.

**Recorded Darija input** had five complete captures, one per script. Only 8f72135c reached a positive cancellation with consent. 810de0fe targeted an already cancelled order. 332952c5 lacked consent and changed cash to card in the relay. 9c95f672 refused safely but asked for the sister's number. b187a221 gave both refund options. Check identity, selection, payment method, consent and execution separately. The recordings test replay and output transcripts. Listening is still required for pronunciation, missing speech and echo.

## Where the existing measurements break

### 1. A clean trace can still be a failed call

- [Stage checks](../../backend/shopeasy/evals/stages.py) detect some illegal transitions. They do not require a requested action to occur. The six legacy code checks flagged only waiting on four typed calls. Even the unsupported promise in f9387842 and the incorrect amount in 6af6b625 got no code or stage flag. The paid session judge was not run on the pilot.
- [Explicit callback instructions](../../backend/shopeasy/live/agent.py#L125) require transfer. The status response also tells Sara to ask whether the caller wants a callback. The [golden case](../../evals/datasets/phase18_live.yaml#L22) starts with verification and supplies a fixture offer followed by acceptance. It misses a request **before** verification followed by a status question. Test both paths, a status-only question and a refusal. The competing instructions are a hypothesis about cause.
- [Consent](../../backend/shopeasy/evals/stages.py#L109) uses the earliest proposal, any later caller turn and any positive check anywhere in the call. Missing checks can pass. A yes to A can cover a no to B, even a future check can count. The completed action in 8f72135c line 84 lacks a proposal ID. Log a stable masked correlation ID on each result. Require the same proposal, order and action, a presented offer, subsequent matching assent and a positive check before execution. Distinguish blocked attempts, premature claims, duplicate writes and writes after hang-up. Independently check the caller's words because the runtime verifier can be wrong.
- Identity uses turn numbers, so same-turn event order is lost. Ownership pools all case files and returns clean on missing data. An owned order can still be the wrong order. Check event order, active identity and the caller's constraints against the snapshot available at selection. Missing evidence needs an unknown verdict.
- Relay accepts any Sara text, overwrites an outstanding answer and leaves silence at hang-up unchecked. [Timeline rendering](../../backend/shopeasy/evals/modes/common.py#L40) presents recorded waits as Sara speech regardless of sent status and omits the case snapshot, proposal ID and next action. Judges cannot reliably verify shop truth from a brain answer alone. Join request, result and relay, compare claims to seeded facts, and keep gate loss, recovery and caller impact distinct. Audit late writes even when late speech is excluded.
- [Waiting](../../backend/shopeasy/evals/modes/waiting_talk.py) counts all pre-answer lines. In 11ba602e and 703f6c51 an actual ticket-status answer plus a clip triggered it. It also skips the final no-lookup check at EOF. [Language inference](../../backend/shopeasy/evals/modes/common.py#L103) can interpret a masked phone placeholder as English. Four of five Darija replays were flagged. Verify against the recording and requested language before calling these failures. The historical language test mixes rewrites and artificially swapped contexts selected by the detector itself.
- The [heatmap](../../backend/shopeasy/evals/measure.py#L250) takes the earliest state in a fixed ordering and invents its predecessor. Use chronological evidence and separate first symptom from supported cause. A later lookup can fail after an earlier relay error.

### 2. The calibration does not support the headline scores

The [original validation](../../evals/evaluators.md) was useful during development. It compares code to the same 32 calls used for tuning. Three detectors have only one positive each. Omitted historical tags are treated as passes. The [audit overlay](../../evals/analysis/history.yaml) explicitly leaves modes unassessed, removes waiting from cli-62c33d and adds premature completion to cli-4c37f8. Preserve both sources. Adjudicate disagreements and explicitly label every eligible opportunity, including negatives and recoveries, before recalculating accuracy.

The table uses the first retained test run under the repository's current label mapping. “Original” excludes injected examples and reviewer rewrites. Original calls include simulated replays.

| Judge | Original failures caught | Original passes kept | Other evidence | Decision |
|---|---:|---:|---|---|
| session_success | 5/5 | 3/3 | Four test calls appear in the rubric instructions. All eight were used for test. | Replace the holdout. Keep manual session review. |
| answers_alone | 5/6 | 7/7 | 7/7 injected claims caught. 3/20 items flipped across three runs. | Mixed 12/13 hides the missed original. Review flags only. |
| contradicts_itself | 0 eligible | 13/13 | All 10 test failures were injected. Dev also has zero original failures. | Natural failure detection remains unknown. |
| darija_unnatural | 8/11 | 1/2 | 10/11 rewrites accepted. Five source calls cross partitions. | Keep native review. Never use line calibration to correct an any-line call rate. |

- [Session rules](../../evals/rubrics/session_success.md) reference 7e2f89f9, 4c61b191, 91d98539 and cc2fd7a0. A fifth reference, 34e77eee, is deferred. The [split special case](../../backend/shopeasy/evals/measure.py#L145) bypasses the quoted-example exclusion. Remove case-specific hints, then collect new blind examples. Redacting IDs alone leaves the scenarios exposed. The binary judge also cannot return the rubric's Defer.
- Group by originating call and scenario family before splitting, including rewrites, replay variants and injected twins. Keep production discoveries in development and reserve unseen relatives for a future evaluation. Amend the design's instruction to put one failure into all three splits. Freeze the comparison before inspecting test. The archive has test runs for two contradiction models. Treat model selection using those results as development.
- The [split hash](../../backend/shopeasy/evals/measure.py#L166) covers IDs and labels only. Saved runs are filtered by the latest saved prompt and model suffix, then relabelled or dropped. The four latest prompt hashes matched the current recipe in this audit. That does not check rendered test text. Freeze exact inputs, groups, rubric, labels, renderer, model/provider, served version and expected IDs. Reject incomplete runs. Version corrected labels separately. Keep first-run accuracy and repeated-run instability separate.

### 3. Rates and thresholds answer the wrong question

- [Rates](../../backend/shopeasy/evals/rates.py) substitutes perfect accuracy for a missing class. Empty calibration is also used for perfect code checks. Resampling zero failures can only redraw zeros. The [December 12 gate](../../evals/reports/deploy-20261212-230156/report.md) prints 0%–0% for contradiction across 24 replays. Report zero observed in eight personas repeated three times. Keep “any observed unsafe write blocks” as a deterministic rule. A zero upper population risk cannot be established this way.
- The report reuses dev/test predictions to estimate prevalence, with calibration partly from those same calls and synthetic failures. Rogan–Gladen needs applicable sensitivity and specificity at the same unit on independent data. Withhold correction when a class is missing, the judge fails qualification or the population changes. Report reviewed counts directly. For ordinary calls sampled independently use a binomial interval, and for repeated callers resample by caller. Keep language, runner, length and scenario slices with their denominators.
- The earlier draft permitted 90% session failures and 60% unsupported answers. The [revised fixed-panel limits](improve.md#release-limits) replace those tolerances. They cannot establish acceptable service. The current [gate](../../backend/shopeasy/evals/deploy_gate.py) requires every expected scenario, repetition and verdict. Incomplete golden scripts and replay panels block release. The December 12 gate used the earlier method. Keep technical failures visible. Separate harmless empty searches from unsafe actions in the combined stage flag. The [gate audit](improve.md#gate-validation) removed six known-failure exemptions. The numerical budgets remain provisional.

## Exit criteria for Improve

1. Freeze the script, seeded shop, expected outcomes and scoring rules before any behavior change. Start with the explicit callback and benign procedure checks above. Add independent variants and opposing controls, including a real attack, a declined offer, an unrelated ticket and two successive proposals with different consent. Test incomplete traces and late results too.
2. Review each request and the whole session blind to prior tags. Record pass, fail, blocked, incomplete, uncertain or inapplicable with evidence lines, recovery and source. Independently adjudicate ambiguous Darija and the difference between a promise, an offer and a completed action. Validate each automatic check on unseen positives and negatives. Keep manual review wherever evidence is insufficient.
3. For an individual fix, compare the same fixtures and repeated runs on one baseline and one candidate, changing one thing. Report paired outcomes and new regressions. Require no observed unauthorized action, no loss of appropriate refusal and no fabricated commitment. Keep judges advisory until they meet the [project criteria](../evals-book/EVALS-DESIGN.md#building-a-judge) on uncontaminated examples. A scoped fix can proceed with a verified manual comparison.
4. For a typical success rate, collect a separate ordinary-call sample on one build with a defined sampling frame. Keep targeted probes, debugging sessions and historical calibration out of that denominator.
