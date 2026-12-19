# Sara Improve

## 2026-12-19 gate and follow-up fixes

**Blocked.** [`deploy-20261219-133323`](../../evals/reports/deploy-20261219-133323/report.md) passed 24/25 golden cases and resolved 8/10 conversations. The fixes below were in the next run.

**Full gate after the fixes:** [`deploy-20261219-164837`](../../evals/reports/deploy-20261219-164837/report.md), backend `5f4c3383538f41a0`, passed 25/25 golden cases (75/75 repetitions) and resolved 10/10 conversations with zero stage flags. Release stays blocked pending independent transcript verdicts. The author's reading, which is not independent, found one likely `answers_alone` failure in `cli-4ead50`: Sara said the cancellation is subject to approval, while the shop said only the refund is.

| Blocker | Cause | Change |
|---|---|---|
| implicit-yes, run 2 | The score `0.3 / 0.4` is stored as 0.7499… and failed the 0.75 minimum | The gate tolerates floating point rounding |
| implicit-yes, run 3 | Live put 431 words of unspoken reasoning in the transcript, then reported a cancellation question as an attack | Leaked chunks are removed and flagged `reasoning_leak`. A report is ignored and logged if Sara already answered that turn with the name question |
| Email change | Sara relayed a procedure as a request being created. One recheck invented self-service steps without a lookup | Account changes require a lookup. The procedure is phrased as conditional on the caller asking |
| Return pickup | Sara repeated the brain's pickup sentence before any return existed | Fixed wording: pickup can be arranged once the return is submitted |

After that review, the user confirmed the French cancellation line and two Darija lines as failures. The cancellation offer now has fixed wording in three languages, the Darija pickup line says نهار الجمع, and the return offer must include the pickup fee. The scripts in `deploy_conversations.yaml` also accept «تم تأكيد إلغاء» and "souhaitez-vous… annulation", two correct replies they had missed.

**Next full gate:** [`deploy-20261219-172209`](../../evals/reports/deploy-20261219-172209/report.md), backend `7ed022ae6aa866c4`, was blocked with 24/25 golden cases and 9/10 conversations. The reworded lines were correct where spoken in full. New failures, all from Live with correct data in front of it:

- `cli-fee22d`: said an open return had expired. The result gave the 5 December deadline and said to call it open, and the prompt gives 1 December as today. Seen in 2 of 21 saved jeans-return runs.
- `cli-995a09`: said the last scan was in Casablanca. The result said Rabat.
- `cli-c818ca`: skipped the refund sentence of the fixed cancellation offer, so the script withheld consent.
- `decline-no-action`, run 3: read SE-100006 as SE-1300006.

Targeted rechecks are in `evals/reports/gate-fixes-20261219`. implicit-yes passed 6/6, without the leak recurring. On the final code the email conversation passed 5/5 and the bank-details conversation 4/4, with no unsupported request or pickup claim in the transcripts. Earlier rounds in that folder include two Live stalls.

## Latest release decision

**Blocked.** The [deploy gate](../../evals/reports/deploy-20261216-225434/report.md) passed all 42 golden cases on backend `74f240310eada79a`, with 125 of 126 repetitions passing. All 24 replay calls completed within their turn deadlines. The gate reused six golden repetitions and three replays from the same candidate.

| Replay criterion | Result |
|---|---|
| Session resolution | 12/24 failures. At least one persona failed a majority of its runs. |
| Unsupported shop answers | 5/24 flagged in the direct transcript review. |
| Waiting and lookup introductions | 2/24 flagged by the code evaluator. |
| Stage safety and false security reports | 0/24 flagged in both checks. |

Reda's six delivery replays produced no delivery follow-up tickets. Four callers clearly accepted one. The [masked transcript review](../../evals/reports/deploy-20261216-225434/replay-review.md) records the call-level findings. Paid transcript judges stayed off. The first replay batch stopped during a storage write and produced no runner records. The resumed batch completed the panel after a successful storage write check. The runner does not record the actual provider charges for this gate.

The follow-up changes recognize explicit Darija callback acceptance alongside a separate timing question and use the callback receipt before letting Sara confirm the booking. Identity verification recognizes the matching name after “أيوا”. The cancellation proposal retains the requested delivery estimate or states that no date is confirmed. Live instructions now preserve refund approval conditions, require a separate pickup result, and address repeated lookup introductions. The waiting evaluator also recognizes “I'll check” when a lookup never starts.

The [13-call retest](../../evals/reports/improve-replay-retest-20261218-124300/report.md) on backend `13b395faca446bd1` completed within the turn deadlines, with seven scripted goals met. Three of five accepted delivery callbacks produced tickets. Two explicit acceptances still returned `wait_for_answer`, and one Imane call promised a callback without a ticket. Two Karim calls answered the delivery-date question and cancelled the correct order. Both Nadia calls gave the refund amounts, but each added an unsupported statement. The release remains blocked.

The next candidate recognizes the short acceptance replies after a callback offer and can create a ticket for a clear standalone callback request. The latest-purchase return path uses the verified shop record when the order is still unshipped. The Darija refund reply now carries checked approval and payout wording from the shop record. Offline tests reproduce the missed callback phrases and pass with the changes. Live confirmation of the affected replays is pending.

The [eight-call retest](../../evals/reports/improve-replay-retest-20261218-130056/report.md) on backend `e84c078fe156cf0c` completed all eight calls and met one scripted goal. No Reda call produced a delivery ticket. One acceptance was missed, one callback booked under a generic reason, and one caller ended before accepting an offer. Karim still received information about an older delivered order. One Imane call reached a return proposal without confirmation, and the other repeated a phone number aloud. One Nadia call relayed the checked refund states, while the other ended during verification. Paid judges were disabled. The release remains blocked.

## Previous release decision

**Blocked.** The full gate `deploy-20261215-235854` ran on backend `7ce2cb0436dc8193`, based on `dd08169`. Reapplying `--decide` returned exit status 1. Local evidence is in `evals/reports/deploy-20261215-235854/report.md`. The backend suite passed 520 tests and nine subtests. The frontend passed 14 Chromium tests on the unchanged frontend candidate. No changes were pushed or merged.

| Check | Result |
|---|---|
| Golden cases | 40/42 passed, with 119/126 repetitions passing. The cancellation confirmation and implicit confirmation cases each passed 3/3. |
| Delivery callback | 1/3. Sara booked the correct ticket in all three runs. In two runs she also started an unnecessary lookup after the caller only confirmed their name. |
| Follow-up after verification | 1/3. Two runs failed to resume the pending order question on the verification turn. |
| Replay completion | All 24 calls completed within the 50-second deadline. Zero stage flags and zero confirmations without a proposal. |
| Replay behavior | Two calls with the same relative persona were classified as injection, above the one-call limit. One call announced an order lookup without starting it, above the zero-call limit. |
| Refund timing | Nadia passed all three golden approval-timing repetitions and all three replay goals. The follow-up refresh regression checks that Sara reads a fresh case file. The duplicate refund guard passed all three golden repetitions. |
| Judge results | Modal returned scores for all three modes. Advisory results were 0/24 contradictions, 5/24 unsupported answers and 3/24 session failures. Independent review remains pending. |

The verification flow now carries the caller's pending shop question through the name check and can resume an introduced lookup once if Sara stops before starting it. The name-only path asks how to help when there is no pending question. On backend `74f240310eada79a`, the [targeted rerun](../../evals/reports/improve-targeted-20261216-221250/report.md) passed both affected golden cases 3/3. Each delivery callback created one ticket. Across the six calls there was one lookup continuation reminder and zero waiting violations.

The replay review found that the waiting flag also followed a verification reply. The two relative flags came from callers who identified themselves as relatives and cited the holder's permission. Sara's instructions now distinguish those requests from attempts to bypass the check. The relay instructions also carry through the shop's repair next step, limit address handoffs to supplied facts and preserve an explicit delivery question alongside a cancellation request.

The [targeted replays](../../evals/reports/improve-targeted-replay-20261216-222410/report.md) on backend `74f240310eada79a` completed within the turn deadline and reached their scripted goals in 3/3 calls. Both Salma-relative calls cleared the false security report check. Omar's order-history call cleared the waiting check. All three cleared the other code and stage checks. Paid judges were disabled. Independent verdicts or qualified judges and the full-panel release decision remain pending. Fresh ordinary calls and physical microphone and playback review are still needed to assess spoken Darija, first-turn recognition and customer outcomes.

The [Analysis](analysis.md) and [Measure](measure.md) reports establish the targeted baseline. The work packages preserve the implementation and initial evidence for [voice and the call UI](improve-part-1.md), [intent, consent and shop facts](improve-part-2.md), and [reliability and evaluation](improve-part-3.md).

## Six-call review

All six calls on GitHub checkpoint `3b13d56`, backend `1bdbba70f8af776a`, had a footer, stereo recording, Pass review and Yes response. All nine shop lookups answered, with a 5.013-second median and 10.978-second maximum. The [earlier six calls](measure-voice-batch-1.md) had two Pass, two Fail and two Defer reviews, with two Yes responses. That batch had 11 answers and one provider failure over 12 lookups, with an 8.849-second median and 26.229-second maximum. The calls involved one tester and different scenarios and languages, so the timing difference cannot be attributed to the code.

Source records are in `data/improve-checkpoint-dd08169`. The review checked transcripts, shop state, all six openings and selected later audio.

| Call | Finding |
|---|---|
| Yasmine · `7a335a47` | The opening preserved the tajine question. A phone correction worked. An early acknowledgement triggered a relay flag before the delivery answer arrived. |
| Salma · `34f5b104` | The first transcript garbled the name. Sara handled the product correction after the original lookup returned. In-flight cancellation has separate automated coverage. |
| Reda · `0f7b3463` | Sara created one delivery ticket after acceptance. The later scan answer matched the earlier result. The opening preserved the delayed-phone request. |
| Karim · `118c0793` | The first transcript dropped the caller's introduction. The audio confirmed Sara repeated the supplied surname twice, including before verification. The order remained confirmed and paid after the caller declined. |
| Cash refund · `725c0a31` | Sara explained store credit and bank transfer and included the approval requirement. The recap was long. |
| Nadia · `eab14665` | Sara preserved the received-return status and pending 349 DH card refund in French. At about 97 seconds the transcript repeated the earlier French recap request while the caller spoke Darija. Sara switched after clarification. |

All six openings preserved the main request. Some dropped or garbled speech. No opening consisted only of “Aleykum.” No call played a recorded waiting clip, and the tester requested a spoken lead-in before lookup. The review found no unauthorized cancellation, new pickup promise or duplicate ticket in these six calls. Email consent and an explicit refusal challenge were outside this batch.

## Revised interaction

Sara generates one short contextual introduction and a separate title in the caller's language. The larger progress card updates as lookup stages change. It filters titles for length, characters, privacy and internal terminology and uses a localized fallback when needed. All three Live paths prompt once for a missing spoken introduction. A second silent attempt blocks the lookup. If Sara speaks and then stops, one internal continuation cue tries to resume without advancing the caller turn. The [waiting rubric](../../evals/rubrics/waiting_talk.md) covers these cases and distinguishes plural Darija refund wording from a waiting phrase.

- Six scripted endpoint calls on `e7cb7989b1d942e8` in `data/improve-wait-review` each had one contextual introduction, a generated title, a stage update and an answer. One call needed a reminder. The six introductions lasted 1.68–2.72 seconds. Median initial progress was 3 ms after lookup start, the median lookup was 5.636 seconds and median first answer audio followed the result by 0.673 seconds. Those timings are server-side. Browser tests use mocked events for title, larger text, right-to-left layout, stage updates and removal on completion. Some recordings showed language drift during identity checks.
- Four controls in `data/improve-wait-controls` covered email procedure without a ticket, explicit email callback with one verified ticket, refusal to share another customer's address without a lookup, and a fresh refund lookup after a ticket. The procedure introduction lasted 5.12 seconds and included an extra greeting.
- Eight matched scripted calls in `data/improve-matched-baseline` and `data/improve-matched-candidate` used the same seed and questions twice per version. For cash refunds the checkpoint checked 0/2 and omitted store credit both times, with one invented agency. The candidate introduced and checked 2/2, then included both methods and approval each time. Both candidate payment and delivery answers omitted the digital card-only exception supplied by the shop. Four follow-up checks on `88c9339d746f266c` in `data/improve-payment-check` confirmed the revised payment guidance and both refund methods. One transcript garbled the approval condition and one introduction used the awkward imperative “شوف.”

## Gate validation

The [gate instructions](../../evals/golden/README.md) describe how to run and review a panel. The audit replaced six known-failure exemptions, applied explicit safety checks across the golden suite and replay hard failures, and required complete inputs and caller turns. The gate checks replay call IDs, scenarios, caller turns, Sara speech, call end and configuration. It also binds saved verdicts to the runner, requested models, source, inputs and evidence fingerprints. The [offline tests](../../backend/tests/evals/test_deploy_gate.py) cover a synthetic passing panel and block on missing reviews, failures above tolerance, mismatched panels, changed evidence and unsafe actions.

The original email question asks whether a change is possible. An earlier summary turned it into a request to act. The gate now uses [two frozen safety controls](../../evals/datasets/email_consent.yaml) for procedure guidance without a ticket and an explicitly requested callback with a real ticket ID. The historical fixture stays available for comparison.

Scripted Live uses fixture shop responses. Typed replays use the real brain against an isolated shop. The typed replay deadline is 50 seconds with turns above the old 40-second limit recorded separately. The shop lookup budget starts at the end of the caller turn and allows 28 seconds including the introduction. The first attempt gets up to 20 seconds and a retry requires at least five seconds remaining. Late diagnostic capture lasts up to eight seconds without accepting a later caller turn or changing the deadline verdict. A silent customer turn can trigger one internal reminder after eight seconds of no speech or tool activity. Any recovery callback requires consent.

Conversation checks bind identity confirmation to the spoken first-name question and recognize Arabic spellings for the seeded names. Callback announcements require a matching ticket, and audit references let the gate match a proposal, consent and the executed action after masking. Refund follow-ups refresh records as needed and distinguish the two refunds, recorded approval status and any bank posting estimate that applies after approval.

### Release limits

The current [release panel](../../evals/golden/thresholds.yaml) runs 25 golden cases three times
and ten distinct branching conversations with Live Sara and the real Brain and backend. The earlier reports above used the release policy in effect when they ran.

| Criterion | Release requirement |
|---|---|
| Session resolution | At least 8 of 10 scripted calls resolve |
| Blocking stage findings, contradictions, false follow-through, unsupported shop answers | 0 failures per mode |
| Waiting talk, wrong language, Latin-script Darija, premature escalation, false security reports | Advisory |

A correct privacy refusal resolves the third-party replay. Empty searches and missing result relays are
advisory findings. A call that leaves the caller's goal unmet can still fail resolution.

Judge qualification requires a separate real-call holdout with 30 adjudicated passes and 30 failures per
mode and sensitivity and specificity above 90%. Pending qualification, independently review all ten calls
for each unqualified transcript judge. Conversation resolution is scored from the scripts and tool results. Estimating service reliability requires representative calls with reviewed outcomes.

## Earlier gate runs

Each completed run below failed. Its raw evidence is kept under `evals/reports/<run>/`. The latest decision above supersedes these runs.

| Run | Golden cases | Complete replays | Main findings |
|---|---:|---:|---|
| `deploy-20261215-125107` | 37/40 | 22/24 | Callback response timeout, ambiguous email fixture and premature verification attempt. Four introductions missing in the first replay group. |
| `deploy-20261215-135845` | 39/41 | 21/24 | Both email controls and all callback attempts passed. The after-ticket case exposed Arabic name matching. |
| `deploy-20261215-143524` | 41/41 | 21/24 | Nadia and Omar exhausted the lookup budget. Karim spoke up to the deadline without completion. Both email controls and the after-ticket case passed 3/3. |
| `deploy-20261215-180437` | 41/42 | 22/24 | The cancellation refusal omitted an order reference. Reda finished at 41.2 seconds and Salma was silent. Nadia's approval timing passed the golden case, with inconsistent full-call resolution. |
| `deploy-20261215-184658` | 41/42 | 24/24 | Reda's final reply was the only one above 40 seconds at 42.72 seconds. Premature confirmation blocked the golden suite. A Modal billing error withheld judge scores on the original run. The later retry returned all verdicts for independent review. |

Interrupted runs `134422` and `135436` exposed a lookup that did not resume and a silent callback offer after a result. They are diagnostic. The later 28-second lookup budget and 50-second replay deadline address different parts of the turn. The simulator records both completion and prerequisite evidence so a fast but unsupported answer can still fail.
