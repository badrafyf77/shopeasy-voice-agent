# Live L2 run live-20261206-012227-gemini-4-live

Model `gemini-4-live` · splits decline-darija-01,id-darija-01,id-fr-01 · judges False · OpenAI cost $0.0000 · git `a839dd1`

**Score 1.00** over 11 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the customer's turn) | p50 | p95 | n |
|---|---|---|---|
| first_audio_s | 1.04 | 2.0 | 11 |
| tool_call_s | 0.47 | 0.47 | 1 |
| filler_after_call_s | 0.57 | 0.57 | 1 |
| answer_start_s | 4.77 | 4.77 | 1 |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 8 | 1.00 | 0 | 1.2 / 4.77 |
| fr | 3 | 1.00 | 0 | 0.95 / 2.0 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.2 / 4.77 |
| identity | 6 | 1.00 | 0 | 1.01 / 2.0 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

