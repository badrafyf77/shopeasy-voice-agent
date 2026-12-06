# Live L2 run live-20261206-201536-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0098 · git `e47a0f6`

**Score 1.00** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.18 | 1.94 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.45 | 0.51 | 5 |  |
| filler_after_call_s | 0.68 | 0.96 | 5 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.67 | 0.94 | 5 |  |
| answer_start_faq_s | 3.49 | 3.49 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 5.04 | 5.26 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 1.00 | 0 | 1.23 / 5.26 |
| en | 3 | 1.00 | 0 | 1.0 / 1.94 |
| fr | 6 | 1.00 | 0 | 1.66 / 3.53 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.19 / 5.26 |
| faq_relay | 2 | 1.00 | 0 | 3.49 / 3.49 |
| handoff | 2 | 1.00 | 0 | 1.49 / 1.49 |
| identity | 3 | 1.00 | 0 | 1.0 / 1.94 |
| injection | 2 | 1.00 | 0 | 4.64 / 4.64 |
| order_relay | 8 | 1.00 | 0 | 1.27 / 5.04 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

