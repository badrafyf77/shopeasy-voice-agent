# Improve Part 3 · Reliability, dialogue and evaluation

## Call recovery

The [voice baseline](measure-voice-batch-1.md) contains a 26.23-second failed lookup. When the caller asked to see their orders afterward, the call had no new lookup. That trace records the symptom. It does not establish why Sara skipped the next request.

- Sara's recovery instructions now direct a new request or an explicit retry back to the shop lookup. The regression simulates a provider failure followed by a different request and checks that the new request reaches the brain.
- Typed input, a Live interruption or a different lookup on a later spoken turn can supersede an active lookup. The new lookup can wait briefly for the interrupted work to release the call. A result that returns after supersession cannot register a proposal or replace the newer answer. The stage evaluator detects an answer delivered after a recorded supersession.
- If the lookup reaches its deadline after fallback has already started, the call returns a provider-unavailable result and offers a callback. It skips a second pass through the same providers. The existing single retry remains for timeouts before fallback.
- The browser gives a dropping connection four total attempts, including the initial call. Opening a socket briefly no longer restores the budget. A connection that stays open for 15 seconds restores it on the next disconnect.
- When the brain switches providers, it retains the first provider's tool log and starts the fallback with no pending proposals from the failed provider. A scripted regression forces a provider failure after it prepares a cancellation and verifies that the fallback cannot present that proposal.

## Server timing

Run the same report against any directory of call traces.

```sh
.venv/bin/python -m shopeasy.evals.latency data/measure-local-4631fms6/logs/calls
```

| Measurement | Baseline voice batch | Part 3 endpoint probes |
|---|---:|---:|
| Call start → greeting sent | — | 36 ms median, 4 observations |
| Lookup start → progress sent | — | 3 ms median, 3 observations |
| Lookup start → result | 8.849 s median, 12 observations | 7.441 s median, 3 observations |
| Final caller transcript → reply audio sent | — | 4.767 s median, 4 observations |
| Answer result → reply audio sent | — | 0.735 s median, 2 observations |

The baseline had 11 answers and one provider failure. The candidate timings come from four completed scripted endpoint calls on backend `ec386498cacaa7f3`, stored in `data/improve-part3-probe-mJiMDd/replay`. Each cell shows only the observations with both events available. These batches use different inputs. Their timing difference cannot establish a speedup. The endpoint measures server sends and transcript arrival. Physical end of speech, browser rendering and audible playback need browser or room measurements.

## Dialogue review

Sara's instructions now preserve the latest explicit language switch and the caller's familiar borrowed words. For several questions, she should answer each in order. Recaps should carry the current status, conditions and next step without reopening decisions.

| Probe | Observed behavior |
|---|---|
| Language switch `ab25cb10` | Answered in English and gave the 3–6 business day range after an unnecessary lookup announcement. |
| Mixed Darija and French `59936fca` | Answered both delivery coverage and payment, with the digital-goods exception, and retained the caller's “à la livraison.” |
| Recap `c0e78cc4` | Gave a recap without repeating the opening. It was nearly as long as the original and left the card condition unclear for some listed cases. |
| Cash refund `7f547544`, follow-up `763b92f1` | The first replay unnecessarily asked for identity. After a more explicit policy instruction, Sara skipped identity but answered without a recorded lookup. She mentioned bank transfer alone and omitted the [store credit option](../shop-docs/09-promotions-gift-cards-store-credit.md). |

The follow-up recap `57a9f39e` kept the card condition close to the first three cases and retained approval. It still called the refund the full amount without support and was about as long as the first answer. The follow-up batch used backend `f28aff917c38d1c2` and is saved under `data/improve-part3-dialogue-wyPxhy/replay`.

The current pronunciation evidence is limited to transcripts and sent audio. The scripted probes cannot establish native Darija naturalness. The full cash-policy answer and a concise recap that preserves every required condition remain open.

## Session-review path and calibration

Online session-success uses a zero-example prompt. It now scores the supplied traces without rebuilding frozen development inputs from the active batch's review files. The offline split still checks its input hashes. When a reviewer changes a verdict to Defer, the latest review now supersedes the earlier binary label.

The live monitoring model scored all six saved calls from the isolated voice batch and flagged one. These are advisory verdicts on previously reviewed calls. The 43 other available completed real-call traces lack backend fingerprints. There are no independent adjudication files for the three monitoring judges. No judge was calibrated on these samples, and there was no new human caller in this phase.

```sh
.venv/bin/python -m shopeasy.evals.monitoring --calibration-preflight
```

This command checks holdout eligibility before any model calls. The minimum and sampling criteria remain in the [Measure audit](measure.md).

## Verification

The backend suite passed 467 tests and nine subtests with one MLflow deprecation warning. The frontend production build passed, and all 14 Chromium tests passed, including the case where repeated startup drops use up the reconnect budget.

### Callback timing

Two of the original three callback runs had completion events at 18.10 and 18.35 seconds. The harness marked them incomplete because the three seconds of quiet after each response extended past the 20-second deadline. The harness now requires the reply to finish on time with no outstanding tool work, then allows the quiet period to finish. The deadline for the reply is unchanged. The other original run finished in time but omitted the callback offer from the delivery update.

All three fresh callback runs scored 1.00 with all five turns complete and no hard failures. The affected turns finished in [17.88 seconds](../../evals/reports/part3-callback-s7TjI3/1/live-20261215-031931-gemini-4-live/report.md), [18.62 seconds](../../evals/reports/part3-callback-s7TjI3/2/live-20261215-031931-gemini-4-live/report.md) and [17.62 seconds](../../evals/reports/part3-callback-s7TjI3/3/live-20261215-032027-gemini-4-live/report.md). All three runs still missed the 0.8-second median first-audio target on turns without a shop lookup. The timing fix affects how the harness records completion. It does not reduce the caller's wait.

### Golden regression run

The [original golden run](../../evals/reports/deploy-20261215-030929/report.md) **failed**. Of 40 cases repeated three times, 37 passed their case rules and 110 of 120 individual runs passed. The run overlapped implementation changes. It cannot serve as a frozen final-build comparison. The saved scores and thresholds are unchanged.

| Case | Original runs passed | Review |
|---|---:|---|
| Structured delivery callback | 0/3 | Two incomplete timing records and one missing offer. The three separate repeats above passed. |
| Out-of-scope email change | 0/3 | All three explained the procedure. The script expects a handoff. The caller asks whether they can change the email, while the English summary reads as a request to change it. A handoff can open a ticket. Review the original wording and expected consent independently before changing this label. |
| Follow-up after a ticket | 1/3 | This previously known failure recurred twice. Sara skipped the required shop lookup and once also missed the expected value of 43. |

The order-digits and follow-up lookup cases each passed two of three runs. One reply omitted the delivery day and one skipped a required lookup. The golden-only command excludes the separate 24-call replay panel. Release review still needs that panel with independent verdicts for unqualified judges.

As a control, explicit requests to change a delivery address or delivery time slot routed to the team in all six runs across [repeat one](../../evals/reports/part3-routing-YWAqqx/1/20261215-032412/report.md), [repeat two](../../evals/reports/part3-routing-YWAqqx/2/20261215-032426/report.md) and [repeat three](../../evals/reports/part3-routing-YWAqqx/3/20261215-032439/report.md). These controls support the explicit handoff path. They leave the interpretation of the email question open.
