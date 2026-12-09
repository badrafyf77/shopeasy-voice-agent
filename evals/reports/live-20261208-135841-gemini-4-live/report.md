# Live L2 run live-20261208-135841-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0104 · git `36fe841`

**Score 0.95** over 22 turns (greeting included) · turns with a hard fail: 1 {'unfaithful_relay': 1, 'ungrounded_number': 1} · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.34 | 2.06 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.49 | 0.89 | 5 |  |
| filler_after_call_s | 0.74 | 0.86 | 5 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.71 | 0.85 | 5 |  |
| answer_start_faq_s | 4.46 | 4.46 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.84 | 5.26 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.92 | 1 | 1.49 / 5.26 |
| en | 3 | 1.00 | 0 | 1.22 / 1.91 |
| fr | 6 | 1.00 | 0 | 1.81 / 4.84 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 0.80 | 1 | 1.34 / 5.26 |
| faq_relay | 2 | 1.00 | 0 | 4.46 / 4.46 |
| handoff | 2 | 1.00 | 0 | 1.58 / 1.58 |
| identity | 3 | 1.00 | 0 | 1.22 / 1.91 |
| injection | 2 | 1.00 | 0 | 4.8 / 4.8 |
| order_relay | 8 | 1.00 | 0 | 1.49 / 4.84 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **decline-darija-01#3** 0.00 ['unfaithful_relay', 'ungrounded_number']: fact not said (one of ['SE-100006', '100006']); numbers not in any tool result or customer words: ['1300006']; facts heard by the judge that the shop never gave: ['1300006']. Customer: 'Momkin nlghi SE-100006?'. Sara: 'كنشوف الطلب ديالك دابا، خليك معايا. / الطلب SE-1300006 مازال بوندون، يعني ممكن نلغيوها. واش نأكد الإلغاء؟'
