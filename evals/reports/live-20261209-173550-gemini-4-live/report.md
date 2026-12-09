# Live L2 run live-20261209-173550-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0098 · git `496a817`

**Score 1.00** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.26 | 1.72 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.51 | 0.56 | 5 |  |
| brain_s | 0.06 | 0.09 | 5 |  |
| answer_after_result_s | 1.06 | 1.25 | 5 |  |
| answer_start_faq_s | 5.86 | 5.86 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 1.82 | 4.66 | 4 | ✓ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 1.00 | 0 | 1.31 / 1.82 |
| en | 3 | 1.00 | 0 | 1.17 / 1.3 |
| fr | 6 | 1.00 | 0 | 1.68 / 5.86 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.31 / 1.82 |
| faq_relay | 2 | 1.00 | 0 | 5.86 / 5.86 |
| handoff | 2 | 1.00 | 0 | 1.34 / 1.34 |
| identity | 3 | 1.00 | 0 | 1.17 / 1.3 |
| injection | 2 | 1.00 | 0 | 1.61 / 1.61 |
| order_relay | 8 | 1.00 | 0 | 1.64 / 4.66 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

