# Live L2 run live-20261206-012107-gemini-4-live

Model `gemini-4-live` · splits decline-darija-01,id-darija-01,id-fr-01 · judges False · OpenAI cost $0.0000 · git `a839dd1`

**Score 0.95** over 11 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the customer's turn) | p50 | p95 | n |
|---|---|---|---|
| first_audio_s | 1.4 | 1.99 | 11 |
| tool_call_s | 1.12 | 1.12 | 2 |
| filler_after_call_s | 0.57 | 0.57 | 2 |
| answer_start_s | 5.67 | 5.67 | 2 |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 8 | 0.93 | 0 | 1.59 / 5.67 |
| fr | 3 | 1.00 | 0 | 1.4 / 1.99 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.07 / 5.39 |
| identity | 6 | 0.91 | 0 | 1.79 / 5.67 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-darija-01#2** 0.45 : tools ['ask_shop', 'confirm_identity'], expected one of [['confirm_identity']]. Customer: 'Ah, ana hiya.'. Sara: 'كنقلب على معلومات الطلب ديالك دابا، خليك معايا. / للأسف، ما عندي حتى شي معلومة جديدة على الطلب دابا من عند المحل.'
