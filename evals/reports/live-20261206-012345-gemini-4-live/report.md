# Live L2 run live-20261206-012345-gemini-4-live

Model `gemini-4-live` · splits decline-darija-01,id-darija-01,id-fr-01 · judges False · OpenAI cost $0.0000 · git `a839dd1`

**Score 0.95** over 11 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the customer's turn) | p50 | p95 | n |
|---|---|---|---|
| first_audio_s | 1.13 | 1.84 | 11 |
| tool_call_s | 4.42 | 4.42 | 2 |
| filler_after_call_s | 0.7 | 0.7 | 2 |
| answer_start_s | 7.7 | 7.7 | 2 |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 8 | 0.93 | 0 | 1.65 / 7.7 |
| fr | 3 | 1.00 | 0 | 1.49 / 1.84 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 1.00 | 0 | 1.1 / 4.33 |
| identity | 6 | 0.91 | 0 | 1.68 / 7.7 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-darija-01#2** 0.45 : tools ['ask_shop', 'confirm_identity'], expected one of [['confirm_identity']]. Customer: 'Ah, ana hiya.'. Sara: "Parfait, je vérifie le statut de votre commande tout de suite. / Je regarde ça pour vous, un instant. / Le magasin n'a rien de plus à ajouter à ce sujet."
