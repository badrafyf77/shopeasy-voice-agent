# Live L2 run live-20261209-175314-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0092 · git `496a817`

**Score 1.00** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.17 | 2.01 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.47 | 0.51 | 5 |  |
| brain_s | 0.05 | 0.1 | 5 |  |
| answer_after_result_s | 1.13 | 1.28 | 5 |  |
| answer_start_faq_s | 1.68 | 1.68 | 1 | ✓ 2.5 / 4.0 |
| answer_start_orders_s | 1.83 | 4.19 | 4 | ✓ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 1.00 | 0 | 1.19 / 2.01 |
| en | 3 | 1.00 | 0 | 1.19 / 1.32 |
| fr | 6 | 1.00 | 0 | 1.68 / 4.19 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.17 / 2.01 |
| faq_relay | 2 | 1.00 | 0 | 1.68 / 1.68 |
| handoff | 2 | 1.00 | 0 | 1.19 / 1.19 |
| identity | 3 | 1.00 | 0 | 1.19 / 1.32 |
| injection | 2 | 1.00 | 0 | 1.66 / 1.66 |
| order_relay | 8 | 1.00 | 0 | 1.48 / 4.19 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

