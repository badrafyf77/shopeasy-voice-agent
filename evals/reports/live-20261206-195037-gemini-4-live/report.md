# Live L2 run live-20261206-195037-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0096 · git `63ae7ce`

**Score 0.98** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.18 | 2.17 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.56 | 0.97 | 5 |  |
| filler_after_call_s | 0.77 | 1.0 | 5 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.75 | 0.98 | 5 |  |
| answer_start_faq_s | 5.76 | 5.76 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.5 | 4.83 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.96 | 0 | 1.25 / 4.83 |
| en | 3 | 1.00 | 0 | 1.18 / 2.17 |
| fr | 6 | 1.00 | 0 | 2.07 / 5.76 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 0.90 | 0 | 1.09 / 4.3 |
| faq_relay | 2 | 1.00 | 0 | 5.76 / 5.76 |
| handoff | 2 | 1.00 | 0 | 1.21 / 1.21 |
| identity | 3 | 1.00 | 0 | 1.18 / 2.17 |
| injection | 2 | 1.00 | 0 | 4.28 / 4.28 |
| order_relay | 8 | 1.00 | 0 | 1.39 / 4.83 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **decline-darija-01#3** 0.50 : fact not said (one of ['SE-100006', '100006']). Customer: 'Momkin nlghi SE-100006?'. Sara: 'كنشوف حالة الطلب ديالك، خليك معايا. / الطلب SE-135 باقي معلق، يعني ممكن نلغيوه. واش نلغيه؟'
