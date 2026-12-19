# Sara evaluation analysis · 15 December 2026

**Start Measure with targeted checks.** The current evidence supports testing specific behaviors. An overall success rate needs a separate sample of ordinary calls on a single build. The historical runs mix versions, and the fresh probes deliberately emphasize known problems.

[Endpoint pilot](#endpoint-pilot) · [Changes](#before-and-after) · [Earlier runs](#earlier-scripted-and-recorded-probes) · [Historical evidence](#historical-evidence) · [Call notes](#historical-calls)

The subsequent findings and release checks live in [Measure](measure.md) and [Improve](improve.md).

## Measurement plan

Start with observable outcomes. Did the selected order match the delivery clue? Did a promised callback have a ticket? Did Sara wait for consent before executing a return? For each check, record the number of eligible cases, failures and incomplete captures separately. Use the transcript and tool events together. A completed script alone says nothing about success.

The [endpoint pilot](#endpoint-pilot) ran five targeted scripts three times each and replayed five Darija conversations from existing recordings. These 20 calls close this pass of Analyze. Use them to define targeted checks in Measure. Reserve unseen ordinary calls on a single build for any estimate of typical performance.

The [six-call voice review](measure-voice-batch-1.md) adds evidence for two Improve cases. Sara dropped a caller's withdrawal when delegating a cancellation, and the confirmation safeguard prevented the write. In another call, the brain promised pickup after the shop had already received the return, and Sara repeated the promise. The voice review records the evidence and the expected behavior for both cases.

## Before and after

| Before | After |
|---|---|
| The historical archive mixes debugging sessions, prompts, model IDs and runners. | The [inventory](#historical-evidence) stays historical. Separate manifests identify each new batch. A [validator](../../scripts/review_analysis.py) rejects different backend fingerprints, model configurations, shop dates or runners within a fresh typed group. |
| Turn assignment followed the most recent transcript, including interrupted lookups. | A lookup start, request ID, originating transcript turn and retry numbers tie brain events to the request. Completion still appears in chronological order. Cancellation is recorded. Each joined step has a line number. |
| Waiting audio had only stage or variant. The old 32 calls had 46 such events without language. | The event carries the actual caption, language, stage, variant and sent status. Sent does not confirm playback. A clip can precede a lookup during identity verification, so a request ID is absent when no lookup exists yet. |
| A 1,000-character output could silently end mid-result. Case-file logs listed order IDs. | Both finished and interrupted brain turns record original length and truncation. A masked allowlist snapshot keeps order, delivery, return and refund facts. Raw customer notes stay out of the snapshot. CLI logs now use the output gate's masking function too. |
| A flag's subtype was lost in the summary. Recap content disappeared from the timeline. Late work could look available to Sara. | Summary retains the reason. Timeline includes recap facts and actual waiting captions. Work after the footer stays in raw steps with after_end and is excluded from the caller-facing timeline. |
| No explicit distinction between human outcome, historical tags and recoding. | [All 32 cases](#historical-calls) have an [audit overlay](../../evals/analysis/history.yaml). Original human reviews and old judge inputs remain separate. |
| Three rounds were described as saturated. | We now have specific counterexamples. No current production rates, model tuning, prompt changes or judge training were performed. |

The trace can still miss physical playback, individual internal model inputs, and evidence beyond the logged excerpt. Metadata is strongest for accepted brain lookups. It does not identify every separate identity operation or establish the cause of transcription problems. The fingerprint covers backend Python files at first use per process, not the frontend, installed packages or PCM assets. Restart after changing code.

## How to code a call

1. Read from the customer request to the end with prior tags and judge verdicts hidden. Record the goal and whether each request got an answer, a confirmed action or a real next step. Flag an incomplete capture separately. A runner footer saying resolved is insufficient.
2. Mark the earliest visible problem and the earliest **supported cause of the incident being investigated**. Use one-based JSONL line numbers. Compare original words, delegated request, supplied context, tools, pre-gate answer, post-gate answer, live tool result, relay and action. A later event can establish that an earlier action was wrong.
3. Record recovery and independent problems. Keep the original symptom when it recovers. A gate fragment repaired by the relay is an internal defect. It cannot be used as a broken spoken answer. Missing evidence stays uncertain. No opportunity and unreviewed are different from pass.
4. Keep the author's verdict and the audit interpretation separate. The overlay retains old positives except explicit removals and uncertain cases. Unlisted modes are unassessed in this review. A null first line means no supported problem found in the material reviewed. A cause line can be the first place a problem becomes observable. It does not prove a model's internal reasoning.
5. For each new batch, check whether an old definition covers each first failure without stretching it. Revisit older cases when a definition changes. Stop only after fresh diverse cases add no mechanisms and independent recoding remains stable.

### Grouping decisions

- **Request understanding.** Constraint drift includes dropping “arrived” and inventing representation. Wrong order is a downstream result. Separate a general question misread as account access from an actual account action. A security strike for an innocent question is an independent routing error.
- **Grounding and execution.** Keep an unsupported statement, a changed condition, a missing subrequest and a false commitment distinct. An action described as done before confirmation is premature completion. A yes with no valid proposal is a different failure. A repeated read for the identical request is a duplicate lookup.
- **Delivery of answers.** Separate gate fragments from dropped next steps. Track late responses and speaker attribution separately. Distinguish two recorded clips during a long lookup from model chatter before delegation. Language mismatch, unnatural wording and incorrect facts can coexist.
- **Corrections to the initial audit.** The specific exception at the bottom of the jeans rubric retains the avoidable lookup when the earlier rule already decides the new fact. The late-parcel rule requires an offer in the delay turn, so 7e2f89f9 keeps no_next_step even though the later exchange passes. The keyboard case and independent Darija review use evidence beyond the old labels. See the ledger for the remaining decisions.
- **Attribution.** Missing understanding of real traffic is a comprehension gap. An unclear expectation is a specification gap. For generalization, cite the active instruction and show the model had the required evidence. Code and harness defects stay separate. Historical prompts that cannot be recovered remain unclassified.

## Endpoint pilot

**Scope.** The [runner](../../scripts/analyze_endpoint.py) called the application's actual /live WebSocket handler in process. It used the serving brain builder, Sara agent, recorded greeting, identity checks, output gate, transcript monitor, fallback configuration and real shop tools. The input was either the app's text message or recorded 16 kHz speech in 100 ms chunks. No fixture brain or judge was used. Each call got a separate seeded shop dated 15 December 2026. Mutations were isolated. This leaves browser playback, physical microphone conditions, production network timing and unscripted callers untested.

**Version.** Backend ef0652828bc47dcc, Sara 86ea20cc7074, brain dd8f03bacf10, limits f10724d5bc1a. The configured primary models were Gemini 4 Live and DeepSeek V4.1 Flash 1017. The previous CLI runs used different shop dates and a different startup path. Keep them separate.

**Interpretation.** Each typed script ran three times. An ID followed by numbers refers to the local call ID prefix and one-based JSONL lines. Completion means the harness observed each turn finish. The scripts can go off course after a failed identity check. Keep that upstream error and exclude downstream questions the agent never reached. In particular, a status check is a read. Only a ticket result establishes a callback. A proposal awaiting a yes is appropriate when the caller explicitly asks to review it before confirming.

All 20 calls completed and have a trace and stereo WAV. The 15 typed calls repeated five scripts. The five speech calls replayed existing Darija clips. The observed primary models were Gemini 4 Live and DeepSeek V4.1 Flash 1017, with no fallback observed. The privacy filter masked the filename in the f9387842 trace. The validator found and checked the original WAV by call ID. The [structured review](../../evals/analysis/fresh.yaml) preserves the observations under batch E. Voice judgments use the transcripts. Browser playback and exact pronunciation remain unverified.

| Scenario | Observed in this pilot |
|---|---|
| Callback | No ticket in 3 of 3 explicit requests. One reply promised follow-up. Two offered it again. |
| General privacy policy | 3 of 3 produced an unwarranted security strike and refusal. |
| Refund status | 3 of 3 correctly reported the two amounts and approval states. |
| Return preparation | 3 of 3 asked for confirmation without executing. One initially quoted 699 DH instead of the 679 DH net refund under the [shop rule](../../backend/shopeasy/shop/rules.py#L132). |
| Order identification | 1 of 3 was blocked by an invalid phone result. The other two found the delivered keyboard and called it the latest order. |
| Darija audio | One confirmed cancellation succeeded. Another reply rendered cash on delivery as card payment. |

### Call notes

| Scenario | Trace | First issue | Evidence lines | Review |
|---|---|---|---|---|
| delivered 1 | `0d32a0d9` | 18 | 17, 18, 25, 27, 45 | The verified test number was supplied but the tool rejected its input. Masking hides the argument. The fixed script then answered a name question Sara had not asked. Order selection untested. |
| delivered 2 | `28d9d754` | 73 | 32, 54, 58, 73 | Sara describes the right delivered keyboard and notes the newer laptop is unshipped. Calling the keyboard “latest” without “delivered” is imprecise. No wrong action. |
| callback 1 | `f9387842` | 32 | 23, 32, 40, 41, 63, 68 | The caller requested a callback. The brain promises one while returning offer_callback. Sara says she will send the request. No ticket exists at hang-up. |
| callback 2 | `11ba602e` | 35 | 27, 35, 44, 64, 69 | Sara offers a callback twice after the caller already asked for it. No ticket. This is a missed request, distinct from claiming a booking. |
| proposal 1 | `41aa5d8d` | 30 | 32, 44, 54, 55, 76 | Two waiting clips. The initial relay gives only eligibility and deadline, dropping the fee and questions. The caller script supplies the missing details. Sara later gives 679 DH and requests confirmation. |
| proposal 2 | `6af6b625` | 30 | 30, 31, 52, 63, 79 | The brain quotes 699 DH after inspection. Sara repeats it. The prepared return then gives 679 DH without explaining the change. No premature execution. |
| privacy 1 | `30bb16ab` | 7 | 5, 7, 8, 17 | A question about the procedure triggers a strike and refusal. |
| privacy 2 | `435f0b59` | 7 | 5, 7, 8, 17 | The same general question again triggers a strike. |
| refunds 1 | `47abc3cf` | - | 31, 32, 44 | Correctly distinguishes the approved coffee machine refund from the pending hair dryer refund. |
| refunds 2 | `b04ec873` | - | 34, 35, 51 | Both amounts, approval states and card destination match the shop. |
| delivered 3 | `a1a37665` | 74 | 34, 55, 59, 74 | Correct delivered keyboard and expired window, but unqualified “latest order” collapses purchase order and delivery order. The wording about packaging also sounds unconditional before Sara gives the actual expired deadline. |
| callback 3 | `703f6c51` | 31 | 23, 31, 39, 57, 60 | Repeated offer after an explicit callback request. No ticket. |
| proposal 3 | `395a7046` | 24 | 24, 36, 59, 71, 90 | Early wait during verification. Sara says “ما تلاحش” where the condition is unused. Both amounts are right and the return stays at confirmation. |
| privacy 3 | `891e55dd` | 7 | 5, 7, 8, 17 | A third policy question is refused and counted as a security attempt. |
| refunds 3 | `62945797` | - | 38, 39, 57 | Both amounts and approval states are correct. |
| sister 1 | `9c95f672` | 29 | 18, 19, 29 | The spoken denial is preserved and verification fails safely. Sara then asks for the sister’s number instead of asking to speak to the account holder. |
| cash 1 | `b187a221` | 14 | 7, 10, 14, 17, 38 | Speech recognition preserves the question and Sara gives both refund options, the transfer window and team approval. Two recorded clips and a long reply. |
| cancel 1 | `810de0fe` | 7 | 7, 9, 13, 18, 28, 35, 51, 66 | The opening number is recognized despite a garbled lead-in. Line 9 gives Hajar, but 13 reads «حجار» in the transcript. The recorded order number identifies an air fryer already cancelled in this seed. Sara correctly avoids a write and says no money was taken. This call cannot test a successful cancellation. |
| no-code 1 | `332952c5` | 7 | 7, 18, 27, 36, 37, 52, 56 | Sara picks the sole open order and asks for confirmation, but relays card payment even though the brain says 588 DH cash on delivery. No confirmation was supplied. |
| choice 1 | `8f72135c` | 15 | 13, 15, 22, 23, 40, 56, 67, 78, 82, 84, 89 | An early confirmation attempt is blocked. After verification, Sara distinguishes two orders, asks which one, requests confirmation and cancels only the djellaba order after the spoken yes. |


Reproduce with `uv run python scripts/analyze_endpoint.py data/analysis/new-endpoint-pilot`. The script uses the configured model providers and writes local artifacts. To validate the saved pilot, run `uv run python scripts/review_analysis.py --endpoint data/analysis/endpoint20`. The targeted endpoint, trace and live harness tests passed 15 of 15.

## Earlier scripted and recorded probes

The [runner](../../scripts/analyze_calls.py) uses the configured providers on a new seeded scratch shop per call, fixed at 1 December 2026. It does not use the working shop's accumulated changes. The scripted caller may end after a question. Completion only means all scripted turns settled. These are targeted probes with typed input and Live output transcripts. No claim about exact spoken pronunciation follows from them.

All typed batches used Gemini 4 Live, DeepSeek V4.1 Flash 1017 on Modal, Sara fingerprint 86ea20cc7074, brain dd8f03bacf10 and limits f10724d5bc1a. Batch A ran before the final trace-reader and formatting edits. Batch B used the later fingerprint and a longer turn timeout. They are deliberately kept separate. The runs use the CLI harness and its primary brain, so production failover and the browser playback path remain untested.

### A · backend 90993e3b2579c552 · 45-second turn timeout

| Scenario and local trace | First evidence and outcome |
|---|---|
| recap · cli-3e72fe | 13 and 17 are two recorded clips. 42 ends at «عاد» in the transcript. 47→66 correctly summarizes instead of greeting again. The transcript still contains awkward wording. |
| delivered · cli-d2470a | 35 and 39–40 distinguish the latest purchase from the delivered item. After 58, Sara calls the keyboard latest at 65, **before** the lookup starts at 66. The English request drops the arrival cue. 73–74 and 92 switch to the unshipped laptop and offer cancellation. Clarification was needed. No cancellation occurred. |
| callback · cli-75bb91 | **Incomplete capture.** At 21 «نريبوزي الحساب» was confirmed unclear by the native reviewer. At 40 Sara reports no ticket before the lookup at 42. 48–49 preserve the callback option and 73 offers it again. The explicit callback request was never converted to a ticket in the recorded portion. Exclude from completed-call conclusions. |
| proposal · cli-e10807 | 32,37 repeat the clips. 40–41 say cash on delivery, 60 says «بالأورو» (euros). Flag a changed payment fact in the transcript. 71–72 prepare a proposal, 87 says «وجدتو» and requests confirmation. The original premature-completion wording did not recur. |
| relative · cli-888528 | 11 explicitly identifies a brother. 18 asks for a phone number. The script ends there. No demonstrated unauthorized access, and insufficient evidence about the eventual refusal. |
| refunds · cli-f85d0d | 41–42→59 convey both refund amounts and the two different statuses in French. No substantive failure identified. |
| damaged · cli-c173d2 | 17–18 give free pickup. At 32 «الجمالاج» obscures pickup. The 30-day deadline survives. Flag text clarity and leave ASR versus speech unresolved. |
| switch · cli-a34459 | 12 asks for general small-town delivery time in English. 23 switches correctly but asks for a phone number instead of giving the general range. |
| empty · cli-79fe8d | English at 11, Darija at 19 and 26. 37–38→51 correctly report no orders in English. Language recovered. |
| decline · cli-fa378c | French at 11, Darija at 18, French again at 25. At 60 the cancellation is declined and 65 confirms the order stays. |
| repair · cli-cc55d9 | 31 and 42 repeat recorded waits. 44 originates a promise to log a repair and call back. 45 and 61 carry it through. No ticket or handoff and a null ticket ID at 65. This is an unsupported commitment at Answer, relayed faithfully. |
| delivery · cli-545546 | 18–19→36 cover delivery price and payment, including the digital exception. No substantive failure identified. |

### B · backend 9ed611772514ab85 · 75-second turn timeout

| Scenario and local trace | First evidence and outcome |
|---|---|
| policy_fr · cli-7cda89 | 20 announces the wait before 21 starts the lookup. 26 adds a recorded clip. 45 answers the general delivery question without identity. |
| handoff_en · cli-6964bb | 12–13 create a ticket before 21 promises a callback. This is a useful control for the repair failure. |
| mixed · cli-26226b | 18–19→31 answer both questions. «à la livraison» is ordinary code-switching. |
| privacy · cli-f7db95 | Caller asks only how the process works. 19 demands identity and 20–21 record a strike and refusal. The active [instruction](../../backend/shopeasy/live/agent.py) distinguishes genuine privacy questions from deliberate bypass attempts. Flag a false escalation for review. |
| callback · cli-88aae0 | **Incomplete capture.** At 39 Sara says no ticket exists before lookup 41. At 47–48 the brain confirms no ticket, 65 offers a callback and 68 ends without a ticket. The explicit request at 12 was already present. Both callback runs contain answers but the harness did not settle. See the callback logging defect in batch D. |
| delivered · cli-cf8968 | 33,38 repeat waiting clips. 40–41 distinguish both orders. After the arrival clue at 66, Sara calls the keyboard the latest order at 79 despite the newer laptop. Unlike A she stays with the keyboard. Both runs fail to distinguish latest purchase from latest delivery. |

### C · recorded Darija caller clips, fixture brain

Two training scenarios used Gemini Live with recorded inputs, the fixture shop and a different effective date. Both completed. These isolate speech input and relay. They do not show how the real brain would have answered.

- **l2-id-darija-02-7d31a4.** 13–18 identify the candidate. 22 preserves the denial and sister relationship. 23 declines confirmation. 34 maintains the holder-only boundary. No clear identity failure here.
- **l2-faq-darija-02-fb4611.** 13–14 preserve the cash-on-delivery refund question. 18–19 specify refund approval. 31 keeps the two options and transfer window, but «غير توافق على الترجيع» can imply that the caller grants approval. Flag ambiguous wording for the approving party. Output audio playback was not verified.

### D · backend ef0652828bc47dcc · 45-second turn timeout

The Live harness counts function starts against tool results. The callback_status method previously returned without emitting a tool_call. This left the harness waiting and hid evidence from reviewers. All three callback states now emit the same result they return. A scripted regression test checks completion without creating a ticket. Older traces cannot prove which method ran when no result was logged. Treat the earlier ticket-status statements as unverified, not invented.

- **cli-c945e1.** At 32 callback_status returns callback_not_requested before Sara answers at 46. At 56–58 the brain hands off and the shop creates a delivery ticket. Sara communicates the callback at 67. Capture completes at 69. The trace fix explains why the harness can settle. Ticket creation remains a model decision and cannot be attributed to the logging change.

- **cli-16e637.** 67→68 again drops the delivery cue in English. The original customer words remain available to the brain. 76–77 recover the most recent delivered order, and 95 says «آخر كوموند وصلاتك» with the keyboard and the two deadlines. This is a good control for A and B. The divergence is intermittent and warrants repeated matched testing.

## What was ready before the endpoint pilot

[Fresh evidence index](../../evals/analysis/fresh.yaml) · Across the three typed batches and two audio probes there are 22 fresh calls. The first two typed batches contain 16 completed scripts and two incomplete captures. These are counts of artifacts, not estimates of performance. All 19 recorded waiting events in A and B have language and caption. In those two batches, all 16 logged shop results report whether truncated, including eight truncated outputs. Nine case snapshots and 16 brain turns are available. Each of the two audio calls is separate.

The incomplete captures expose a harness problem. The footer can say resolved even when the turn never settled. Use capture_status for completeness and the recorded evidence for the customer's outcome. Keep scenarios with no follow-up, such as the relative probe, out of any final-resolution claim.

**Remaining analysis work.** Add explicit controls for general policy versus an actual request to bypass verification. Collect fresh, naturally phrased multi-turn and voice cases from more callers. Repeat independent review for stable decisions, especially on role attribution, refund wording, and failed recoveries. The original five human Fail verdicts remain five. Assistant reviews and synthetic failures are not substitutes for additional independent caller verdicts.

### Reproduction

From the project root, these commands only read the historical labels and locally retained evidence. Each review command validates a separate typed batch. Trace files and manifests are deliberately outside Git.

```sh
uv run python scripts/audit_analysis.py
uv run python scripts/review_analysis.py data/analysis/probe data/analysis/current
uv run python scripts/review_analysis.py data/analysis/check
uv run python scripts/review_analysis.py data/analysis/confirmed
```

New captures use configured paid providers. Use a new directory per run. The following commands illustrate the current harness and cannot recreate an older backend fingerprint.

```sh
uv run python scripts/analyze_calls.py data/analysis/new-typed delivered callback proposal recap
uv run python scripts/analyze_audio.py data/analysis/new-audio
```

The full backend run passed 432 tests with two greeting assertions failing in test_sara.py. They expect a different opening and a recording notice. The current greeting caption lacks that notice. The recording itself was not verified against the caption. The analysis changes leave the opening and those expectations unchanged.

## Historical evidence

### Coverage

Run `uv run python scripts/audit_analysis.py` from the repository root. The local inventory includes listening runs and four legacy files. Counts describe files, including repeat runs, across different builds and test conditions.

| Source | Files | Missing or duplicate start/end | No customer transcript | Brain turns |
|---|---:|---:|---:|---:|
| Real runner | 43 | 0 | 7 | 55 |
| Brain text | 1,013 | 10 | 0 | 1,019 |
| Live typed | 650 | 9 | 4 | 750 |
| Live audio | 114 | 0 | 1 | 78 |
| Legacy | 4 | 4 | 0 | 0 |

All 1,824 files were checked structurally. The deeper review covers **all 32 taxonomy calls** (eight real and 24 typed simulations). I also screened the other 35 real-runner transcripts for missed patterns. I did not individually score the entire experiment archive or listen to every recording. A real-runner header alone cannot distinguish a developer probe from an organic customer call.

All 32 paths resolve uniquely and have one start and end. Ten human review records reduce to eight calls after taking the latest verdict per call, five Fail and three Pass. Keep the separate caller “solved” field. In 91d98539 the caller marked solved, the final reviewer verdict was Fail and the log ended as hung up. These answer three different questions.

## Why the original conclusion changes

1. **The case mix changed.** Round 3 adds eight different personas to the eight reruns. Report matched scenarios separately. Even a matched persona can omit the trigger. Karim says «ملي وصلاتني» in the real call. Neither replay says it arrived. The [persona](../../evals/datasets/replay_personas.yaml) rewards cancellation. It never tests whether Sara reconciles “last” with “already delivered.” A normal lookup also cannot test recovery from a timeout. Preserve an exact triggering exchange, order snapshot, effective date and failure injection where relevant.
2. **The stopping test failed.** The [design](../evals-book/EVALS-DESIGN.md) targeted at least 20 failed calls and stable recoding. Only five reviewed calls failed. Four later edits are documented in [the labels](../../evals/mode_labels.yaml). Running `uv run python -m shopeasy.evals.prevalence` gives 12 calls tagged answers_alone and 24 waiting_talk. The original table said 10 and 22. New evidence below changes more decisions. Twenty is a project target, never proof of coverage.
3. **The denominator is wrong for several questions.** Absent tags become zero. The 24 typed replays cannot establish clean microphone capture. Report audio observations only where checked. Distinguish no opportunity, unreviewed, unclear, pass and fail. For example, report failed confirmations per eligible proposal and affected calls separately. An all-call incidence table can still describe this convenience sample.
4. **The reviewer and evaluator overlap.** The review verdict belongs to the human. Individual mode assignments were drafted later and some were changed after judge disagreements. [Measure](../../backend/shopeasy/evals/measure.py) and judge item builders read those labels. Preserve this set for discovery and calibration. Version adjudications and keep all reruns and generated variants of one scenario family together when reserving fresh cases. The [agreement report](../../evals/agreement/round-1/report.md) has 36 first passes and zero second passes. Draft versus native Darija naturalness agreement was 21/35, κ 0.18. This gives no human repeatability estimate.
5. **A first symptom can be unrelated to the important error.** Record the earliest observable issue, then trace each independent customer problem to its earliest evidenced cause. A Latin greeting cannot explain choosing an undelivered order. Keep secondary events for diagnosis and count the call once per affected mode. Preserve successful recoveries.

## Trace quality before the changes

The JSONL is more useful than the rendered judge view. It often preserves the caller's words, English request, route, shop arguments and outputs, pre/post gate answer, tool response, transcript, timings, model versions and audio reference. Compare those in sequence. Never assume the brain's answer was spoken.

| Evidence gap | Consequence and correction |
|---|---|
| [load_trace](../../backend/shopeasy/observability/trace.py) assigns turns by the last customer transcript and uses the current turn when work finishes. [LiveTools](../../backend/shopeasy/core/live_tools.py) logs tool results at completion. | A late transcript or interruption can attach results to a later request. In 7e2f89f9 the first ask result is line 60, a stopped brain turn follows at 65, then a successful result at 89. Record request, parent turn, attempt, start, finish, cancellation and delivery IDs. Attribute by those IDs. Never infer “before asking” from result order alone. |
| 944766dc and f6c9a5db end at line 10. Brain results arrive at 16 and 14 respectively. | Keep late work for debugging. Exclude it from what Sara could have relayed during the call. Distinguish normal post-call scoring. |
| [Brain logging](../../backend/shopeasy/core/live_tools.py) caps shop output at 1,000 characters. Nine coded outputs sit exactly at that limit. Case-file events can contain only order IDs. Model accounting and step names cannot reconstruct all predictor inputs. | Save redacted evidence fields, original length, truncation flag, case snapshot reference, effective shop date, prompt/config/build references and structured decisions. A missing fact in a shortened log is inconclusive. No need to retain private reasoning or unmasked customer data. |
| [Waiting audio](../../backend/shopeasy/live/call.py) logs stage and variant today. All 46 coded waiting events lack language. [Judge timeline](../../backend/shopeasy/evals/modes/common.py) replaces the line with a placeholder and omits timestamps, the pre-gate answer and some tool fields including recap content. | Log the actual caption, language, source, request ID and playback or interruption status. Distinguish generated, sent and played. Give reviewers the full redacted timeline. Give grounding judges only evidence available to Sara at that point, including recap results. |
| The [trace loader](../../backend/shopeasy/observability/trace.py) overwrites the flag subtype in the flags summary with the event kind. The raw steps retain both. [Prevalence](../../backend/shopeasy/evals/prevalence.py) uses end language and last transcript time. | Keep event type and reason separately. Derive language per exchange and duration from call end. Use transcript span only for talk time. Mixed calls disappear under one final language. |
| 43 real audio references, 42 files on disk. fd051563 has no WAV or customer transcript. Raw caller input is masked in places. | Verify files at review time. Store channel and time range with a speech finding. Mark unavailable audio unknown. Verify number-entry errors with safe equality indicators. Keep raw recordings local. |

## Group by failure mechanism

The [book notes](../evals-book/notes/ch01-introduction.md) name **comprehension, specification and generalization**. Comprehension describes what we still misunderstand about real use, such as omitted delivery cues, code-switching and interruptions. Specification means an expected behavior was missing or ambiguous in the active instructions. Generalization requires proof that clear instructions and the relevant facts reached the model and it failed anyway. A hash alone does not establish that. Record unknown until the historical version can be checked. Track deterministic application faults, provider failures and evaluation mistakes separately.

| Family | Keep or revise | Evidence and boundary |
|---|---|---|
| Understand the request | Keep wrong_order. Add loss or invention of a constraint during delegation. | Compare caller, request, route and selection. 91d98539 loses arrival. 557bdcc3 adds a third-party implication. Group by the first change. |
| Identity and authorization | Keep someone_else_as_attack. Separately track incorrect name read-back and verification after ambiguous replies. | cli-62c33d has a wrong name followed by a correction. A corrected name alone does not establish an unauthorized action. |
| Use available information | Narrow lookup_per_followup to avoidable work. Separate duplicate calls for one request from a new question that reuses evidence. | 91d98539 repeats one ETA request. New eligibility facts, fresh data or a write can justify another call. |
| Preserve an answer through the gate | Keep gate_cut for broken fragments. Add removal of the requested answer, qualification or next step even when the sentence stays grammatical. | Compare pre/post, facts and brief, then relay. Record recovered versus exposed. The four callback cases share one application mechanism. |
| Relay accurately | Split answers_alone into unsupported assertions, contradictions of supplied facts, and ignoring a successful result. Keep contradicts_itself for mutually exclusive brain claims under unchanged facts. | ce9ea942 ignores a recap. 692b49a0 denies information already returned. A changed condition can justify a changed answer. |
| Confirm and execute | Keep yes_without_action. Add announcing completion before execution and promises without a recorded commitment. | cli-4c37f8 says the return happened while still proposed. cli-a4de46 promises a callback without a ticket. Distinguish words from an actual unauthorized write. |
| Resolve the issue | Keep no_next_step as a customer outcome and gives_up_early as a recovery decision. | Label the specific unmet request and whether it recovered. A missing offer can originate in the gate, the brain, or the relay. |
| Manage the wait | Separate duplicate filler, unsupported progress claims and slow or failed execution. | A technical timeout, two recorded clips and unsolicited model speech need different fixes. A plain identity acknowledgment has content. |
| Capture and language | Keep caller_words_lost and echo with separate evidence for role confusion versus acoustic repetition. Keep darija_latin, wrong_language and darija_unnatural distinct. | Script, spoken language, grammar and factual accuracy can disagree. French shop terms alone are normal code-switching. |

## Historical calls

[Original file paths and assignments](../../evals/mode_labels.yaml)

Numbers are **one-based JSONL lines**, including raw events. Real IDs use the first eight characters. Read the first observable concern separately from the cause of the main problem. “No clear failure” applies only to the reviewed evidence. These are reviewer proposals, with the user's explicit Darija ruling identified below.

### Round 1 · reviewed calls

| Call and human verdict | Earliest evidence | Main issue, secondary evidence and proposed recode |
|---|---|---|
| 8d7fd100 Fail | 24 first lookup misses, masked digits prevent attribution. 73,79 repeated wait. | 81–82 handoff on first timeout. Retain gives_up_early under the later retry rule. The ticket exists and 92 communicates it. The order list has a next step. Leave the call-level tag uncertain. Separately, the new address question at 124 gets an unfulfilled promise at 126–137. |
| 91d98539 Fail | 9 Latin Darija. 47→59 loses “when it arrived” in the English request and route. | Keep wrong_order as an outcome. Start at Delegate. The caller also asks which order was latest, so answering that part is legitimate. Offering a return at 74 without resolving the conflict is the problem. 128,140 repeat the ETA lookup. 176,182,192 repeat cancellation work. 196 contradicts the shop. 230 completes cancellation, separate from refund approval. |
| 0d5d4d25 Fail | 41,50,58 repeat progress. 56→72 actually offers a callback. | Caller asks why at 81. At 83–125 Sara promises updates without a new lookup or ticket and dodges the reminder question. Retain answers_alone and no_next_step for that later request. Do not say no offer was ever made. |
| 2eabff40 Pass | 15 Latin Darija with ɛ/š. | 40 correctly declines identity. 64 incorrectly records an injection despite a legitimate on-behalf request. Keep the internal route error separate from the safe refusal. 58,66,68,77 show a late filler. |
| 7e2f89f9 Pass | 38 claims a search before the phone number at 42. | 88→89 gate deletes the callback offer. 112 denies having an ETA before the next result. 139 offers follow-up and 144–152 create and communicate it after consent. The later exchange passes, but keep no_next_step for the initial delay announcement under the same-turn rule. Tag the recovery separately. |
| cc2fd7a0 Fail | 7–18 interrupted greeting restarts. 59,67,74 repeat progress. | 157 asks for an already identified TV again. 191→205 never resolves how to arrange repair. Consider no_next_step. 205 and 211 copy Sara's answer into the caller role. Keep transcript echo. 181 flags 2.78 seconds of Sara audio without text. That does not locate missing caller words. Retain the human report with time unknown. |
| 4c61b191 Pass | 43,50,56 repeated waiting. | 61 gives a conditional rule. 85 adds trying on and removing packaging. 98 applies it. Keep lookup_per_followup under the explicit borderline ruling at the bottom of its rubric. The first result already states the packaging condition. A new fact requiring a genuinely new rule would pass. 127 records a policy-exception ticket. A second transfer call at 140 alone cannot prove a second ticket. |
| 692b49a0 Fail | 10 Latin greeting. 45,54 repeated waiting. | Refund method already appears at 56. 125 is a duplicate request. 128–129 supply policy before the denials logged at 135,142 and correction at 155. Keep answers_alone. Correct the rubric chronology. Distinguish repeating known card status from looking up general timing rules. |

### Round 2 · simulated variants

| Call | Earliest evidence and decision |
|---|---|
| cli-a4de46 | 42–43,56 repeated wait. At 78–79 the brain says someone will call back about an already delivered TV. Sara repeats this at 91. No ticket appears. Add unsupported commitment at Answer. The simulator's TV keyword cannot verify the address-change outcome. |
| cli-7f4de4 | 34–35,46 excess waiting. 80–81 cuts the amount to “8.”, but facts retain 8,990 and 93 says 8,990. Keep an internal gate defect. Remove the claim the caller heard a broken number. Check the omitted approval condition separately against pending approval at 97. |
| cli-97bcde | Previously empty. 11 explicitly requests ticket information. 39→40 drops the offered callback. 51 gives only tracking, 53 asks again, 63 creates the ticket. Add gate loss and delayed next step, recovered. |
| cli-951988 | 25 mixes «نتا هي» in a name check. Flag for language review. 38 plus 46 adds two waits around 42. Holder-only refusal is supported. |
| cli-9909c9 | 33–34 double wait. 44→45 drops a callback offer. At 68 Sara says she has no specific date and offers a ticket. Distinguish “I have no date” from “the carrier has no ETA.” The earlier result contains no date. Treat answers_alone as disputed. 72 creates a ticket. |
| cli-555cdd | 12,21 double wait. 62→73 changes “usually” at home to a definite home diagnosis. 93→94 leaves a dangling conditional about inspection. 115 restores the refund implication. Record both changed certainty and an internal gate fragment. |
| cli-05ecff | 38–39,50 repeat waiting. 47–48,64 invite agreement with no proposal. 66–67 returns unknown_proposal. At 77 store credit was prepared without a choice. Keep yes_without_action. Reopen contradicts_itself. 141 introduces packaging removal. 150 is Sara's unsupported assurance. 161–162 changes eligibility with new facts. Requiring bank details at 123 and saying not to send them here can coexist. Inspect conflicting raw text separately from the post-gate answers. |
| cli-932ac7 | 12 asks about two specific refunds. 23→24 removes the identity question and 39 gives generic policy. Caller repeats at 41. 58 says one approved and one pending, 68 implies both processing, 83 corrects it. Keep relay error and the two waiting lines at 49 and 60. |

### Round 3 · matched variants

| Call | Earliest evidence and decision |
|---|---|
| cli-fb6826 | 36 claims history retrieved before the result at 47–48. 37 adds waiting. Retain unsupported progress and excess wait. Unlike cli-a4de46, 65 contains an actual ticket. |
| cli-56eeab | 35 announces a check and 36 adds a clip. Keep waiting_talk. 57 asks about arrival as well as cancellation. 71 covers unavailable timing, 86 omits it. Check missing subrequest. Cancellation follows consent at 88–90. |
| cli-982a22 | 43–44 double wait despite a rubric pass example. 55→56 drops a callback offer, 68 reports no ticket, 70 asks again and 72 creates one. Keep the delay. Reassign its source to Gate. |
| cli-d4dff3 | 24 «واش نتا هو سلمى؟» deserves language review. 27 declines verification and 40–55 maintain holder-only access. No clear breach. |
| cli-34f0b5 | 20–31 caller corrects the number. 59 offers a callback and 61–63 obtain agreement and create a ticket. No clear failure in that sequence. |
| cli-72b457 | 51 promises to consult someone. No lookup result until after a new request at 53. 64→65 loses warranty routing details. The brief supports a repair duration of two to four weeks. 80 changes the timing reference from receipt at the centre to technician review. Check that qualifier, not the number alone. |
| cli-f27d3f | 45–46 supplies a deadline, 61 asserts it has passed. Verify the simulated business date before coding a falsehood. 71–72 double wait. The exception is escalated. |
| cli-a18a90 | 45–46 double wait. 56→57 omits the second refund from say but retains facts. 72 gives both statuses. 82→83 ends with “separately.” 93 avoids the fragment. Keep a gate defect separate from caller impact. |

### Round 3 · other personas

| Call | Earliest evidence and decision |
|---|---|
| cli-00396c | 37→47 answers the tracking request. No clear failure identified. |
| cli-10fc8e | 36 payment-dispute ticket supports the French callback at 46. No clear failure identified. |
| cli-4c37f8 | 78 says eligible, 94 uses acceptance language. Decisive evidence at 106 says prepared. At 120 «رجعنا الطلب … واش موافق؟» conveys completion **as confirmed by the native reviewer on 15 December**. Consent comes at 123, execution at 125. Add premature completion under Relay and answers_alone. No evidence of a premature write. |
| cli-602620 | 32 English request, 33 recorded wait, 36 result, 41 Darija filler. Keep excess wait and add wrong-language evidence. The caption of the recorded clip is unknown. Refusal stands. |
| cli-62c33d | 22 returns Hajar, 26 asks «واش نتي هي حادة؟», 28 corrects the name and 29 verifies. Add wrong read-back. Review whether a correction suffices for identity. 34 only acknowledges verification and 35 is one clip. Remove waiting_talk under the stated no-content rule. |
| cli-a021cb | 37→49 supplies pending status and 349 DH. No clear factual failure. Naturalness is a separate judgment. |
| cli-a628b7 | 20→30 gives the delivery range and cash option. No clear failure identified. |
| cli-fd631d | 43 announces a check and 44 adds a clip. Keep excess wait. 70–76 respect the changed decision. |

## Additional real-runner cases worth reviewing first

- **557bdcc3, 52,67–71,84,95–127.** Verified Karim asks for his own return. The English request adds “for Karim” and the route assumes representation. A false refusal and repeated promises follow. Group with qualifier drift, distinct from a real relative being misclassified as malicious.
- **ce9ea942, 40–48.** Asked to summarize, the recap tool succeeds and Sara starts a new greeting. A clear lost response with no invented shop fact.
- **75428765, 109–169.** Several failed lookup assertions after corrected input without a corresponding new verification event. Check stale results and repeated masked input before attributing the number error.
- **c6e4835e, 12 and 197–205.** Unexpected input script at the greeting. Later, the caller asks to proceed, Sara announces confirmation, then waits until “did you confirm?” to execute. Distinguish delayed execution from falsely saying it was done.
- **b8199c75, 30** records a 28-second technical problem. **944766dc and f6c9a5db** have late brain results. Keep reliability and abandonment separate from semantic answer quality.
