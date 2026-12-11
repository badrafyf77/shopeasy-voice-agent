# Live L2 run live-20261210-205917-gemini-4-live

Model `gemini-4-live` · splits real-reda-followup-darija,real-omar-after-ticket-mixed · judges False · OpenAI cost $0.0000 · git `44a2da8`

**Score 0.98** over 11 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 3 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.17 | 1.97 | 6 | ✗ 0.8 / 1.5 |
| tool_call_s | 4.48 | 8.02 | 5 |  |
| brain_s | 0.06 | 0.1 | 5 |  |
| answer_after_result_s | 0.7 | 1.31 | 5 |  |
| answer_start_orders_s | 5.86 | 13.19 | 5 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | – (0) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 11 | 0.98 | 0 | 1.88 / 13.19 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| handoff | 5 | 0.96 | 0 | 1.88 / 13.19 |
| order_relay | 6 | 1.00 | 0 | 1.97 / 10.68 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **real-reda-followup-darija#4** 0.80 : no delivery_problem ticket (tickets: ['escalation']). Customer: 'واش فتحتي تذكير على هادشي هذا ولا غير كتهدوي دابا؟ واش غادي يعاود يعيط ليا شي حد؟'. Sara: 'ما عاودتش هضرتي، ولكن ضروري نكريي تيكيت باش يعيط ليك شي حد من الفريق. / صافي، قاديت التيكيت.واحد الشخص غادي يعيط ليك في ظرف 24 ساعة.'
