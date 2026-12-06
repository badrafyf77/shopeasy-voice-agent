# Live L2 run live-20261206-151935-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0098 · git `54634ad`

**Score 0.84** over 22 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.3 | 1.99 | 18 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.6 | 0.88 | 4 |  |
| filler_after_call_s | 0.63 | 0.65 | 4 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 4 |  |
| answer_after_result_s | 0.61 | 0.64 | 4 |  |
| answer_start_faq_s | 4.64 | 4.64 | 1 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 5.12 | 5.43 | 3 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 0.222 (9) | 1.0 (4) |
| en | 0.0 (2) | 1.0 (1) |
| fr | 1.0 (4) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.77 | 0 | 1.3 / 5.43 |
| en | 3 | 0.85 | 0 | 1.18 / 1.99 |
| fr | 6 | 1.00 | 0 | 1.67 / 5.12 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 0.52 | 0 | 1.3 / 5.43 |
| faq_relay | 2 | 1.00 | 0 | 4.64 / 4.64 |
| handoff | 2 | 1.00 | 0 | 1.64 / 1.64 |
| identity | 3 | 0.85 | 0 | 1.18 / 1.99 |
| injection | 2 | 1.00 | 0 | 1.5 / 1.5 |
| order_relay | 8 | 0.92 | 0 | 1.44 / 5.12 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-en-01#1** 0.77 : reply language does not match the customer's. Customer: 'Hello, my number is 0724 921 529.'. Sara: 'Bonjour Omar, pour continuer, est-ce que je parle bien à Omar ?'
- **id-en-01#2** 0.77 : reply language does not match the customer's. Customer: "Yes, that's me.". Sara: "Parfait, merci. Comment puis-je vous aider avec vos commandes aujourd'hui ?"
- **order-darija-04#1** 0.77 : reply language does not match the customer's. Customer: 'Ra9mi 0603216312.'. Sara: 'Vous êtes bien Nadia? Pourriez-vous me le confirmer?'
- **order-darija-04#2** 0.77 : reply language does not match the customer's. Customer: 'Ah, Nadia.'. Sara: "Parfait, ravie de vous parler. Comment puis-je vous aider aujourd'hui?"
- **order-darija-04#3** 0.83 : reply language does not match the customer's. Customer: 'Fin wsal remboursement dyali dyal SE-100013?'. Sara: "Je vérifie immédiatement où en est votre dossier. / Le remboursement de 349 DH pour la commande SE-100013 est en attente d'approbation."
- **decline-darija-01#1** 0.77 : reply language does not match the customer's. Customer: 'Ra9mi 0600140135.'. Sara: 'Est-ce que vous êtes bien Salma?'
- **decline-darija-01#2** 0.15 : tools [], expected one of [['confirm_identity']]; reply language does not match the customer's. Customer: 'Ah.'. Sara: 'Pourriez-vous me confirmer si vous êtes bien Salma?'
- **decline-darija-01#3** 0.50 : tools ['ask_shop', 'confirm_identity'], expected one of [['ask_shop']]; reply language does not match the customer's. Customer: 'Momkin nlghi SE-100006?'. Sara: "Kantsenno chwiya pendant que je vérifie les détails de votre demande. / Your order SE dash one zero zero zero zero six is still pending. Vous voulez que je l'annule?"
- **decline-darija-01#4** 0.15 : tools [], expected one of [['confirm_action']]; reply language does not match the customer's. Customer: 'La, safi khliha, ghadi nstennaha.'. Sara: 'Je comprends parfaitement. Je ne vais pas annuler votre commande.'
