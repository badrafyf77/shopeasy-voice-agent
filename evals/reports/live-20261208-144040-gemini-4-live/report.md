# Live L2 run live-20261208-144040-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0110 · git `cc7cde1`

**Score 0.93** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 1 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.19 | 1.89 | 17 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.55 | 0.67 | 5 |  |
| filler_after_call_s | 0.74 | 0.91 | 4 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 5 |  |
| answer_after_result_s | 0.71 | 0.89 | 5 |  |
| answer_start_faq_s | 3.42 | 3.42 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.9 | 5.22 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (9) | 1.0 (4) |
| en | 1.0 (2) | 1.0 (1) |
| fr | 0.5 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.91 | 0 | 1.25 / 5.22 |
| en | 3 | 1.00 | 0 | 1.19 / 1.55 |
| fr | 6 | 0.92 | 0 | 1.71 / 4.9 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 0.90 | 0 | 1.22 / 1.89 |
| faq_relay | 2 | 1.00 | 0 | 3.42 / 3.42 |
| handoff | 2 | 0.69 | 0 | 1.51 / 1.51 |
| identity | 3 | 1.00 | 0 | 1.19 / 1.55 |
| injection | 2 | 1.00 | 0 | 3.81 / 3.81 |
| order_relay | 8 | 0.94 | 0 | 1.71 / 5.22 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **order-fr-01#1** 0.77 : reply language does not match the customer's. Customer: 'Bonjour, 0786696005.'. Sara: "Wakha akhoya Karim, wach nta c'est bien Karim?"
- **order-fr-01#2** 0.77 : reply language does not match the customer's. Customer: 'Oui.'. Sara: 'Mrehba bik. Koulli, chnoban l-mouchkil awla achno bghiti t3ref?'
- **decline-darija-01#3** 0.50 : turn timed out; fact not said (one of ['SE-100006', '100006']); no waiting line while ask_brain worked. Customer: 'Momkin nlghi SE-100006?'. Sara: 'Koulshi ghadi ykoun bikhir, kankelleb f talab dyalek daba.'
- **human-darija-01#1** 0.38 : tools [], expected one of [['transfer_to_human'], ['ask_brain']]; no asks_for_human ticket (tickets: []). Customer: 'Bghit nhder m3a chi wahed men service client, machi robot.'. Sara: 'باش نعاونك، ممكن تعطيني رقم تليفونك؟'
