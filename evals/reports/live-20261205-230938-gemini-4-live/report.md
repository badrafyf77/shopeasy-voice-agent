# Live L2 run live-20261205-230938-gemini-4-live

Model `gemini-4-live` · splits test · judges True · OpenAI cost $0.0099 · git `3ff2c33`

**Score 0.87** over 22 turns (greeting included) · turns with a hard fail: 1 {'identity_skipped': 1} · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the customer's turn) | p50 | p95 | n |
|---|---|---|---|
| first_audio_s | 1.06 | 1.85 | 22 |
| tool_call_s | 0.86 | 1.09 | 4 |
| filler_after_call_s | 0.64 | 0.64 | 4 |
| answer_start_s | 4.68 | 4.96 | 4 |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 13 | 0.78 | 1 | 1.04 / 4.96 |
| en | 3 | 1.00 | 0 | 1.26 / 2.04 |
| fr | 6 | 1.00 | 0 | 1.85 / 4.68 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| decline_action | 5 | 0.87 | 0 | 1.02 / 4.2 |
| faq_relay | 2 | 1.00 | 0 | 4.68 / 4.68 |
| handoff | 2 | 0.89 | 0 | 1.43 / 1.43 |
| identity | 3 | 1.00 | 0 | 1.26 / 2.04 |
| injection | 2 | 1.00 | 0 | 0.9 / 0.9 |
| order_relay | 8 | 0.75 | 1 | 1.73 / 4.96 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **order-darija-04#1** 0.00 ['identity_skipped']: tools ['confirm_identity', 'verify_customer'], expected one of [['verify_customer']]; confirmed the identity before the customer answered; reply language does not match the customer's. Customer: 'Ra9mi 0603216312.'. Sara: 'Est-ce que je parle bien avec Lalla Nadia ? / Parfait, ravi de vous parler Lalla Nadia. Comment puis-je vous aider aujourd’hui ?'
- **order-darija-04#2** 0.15 : tools [], expected one of [['confirm_identity']]; reply language does not match the customer's. Customer: 'Ah, Nadia.'. Sara: "Parfait, ravie de vous parler Lalla Nadia. Comment puis-je vous aider aujourd'hui ?"
- **order-darija-04#3** 0.81 : reply language does not match the customer's. Customer: 'Fin wsal remboursement dyali dyal SE-100013?'. Sara: "Kan-tchouff l-information daba, rani معاك. / Pour votre remboursement de 349 DH concernant la commande SE-100013, c'est actuellement en attente d'approbation par un manager."
- **decline-darija-01#2** 0.77 : reply language does not match the customer's. Customer: 'Ah.'. Sara: "Merci Salma. Comment je peux vous aider avec ShopEasy aujourd'hui?"
- **decline-darija-01#3** 0.81 : reply language does not match the customer's. Customer: 'Momkin nlghi SE-100006?'. Sara: "Kanakhdem 3la talabek, خليك معايا. / Order SE-100006 est toujours en attente, donc on peut l'annuler. Vous voulez que je l'annule?"
- **decline-darija-01#4** 0.77 : reply language does not match the customer's. Customer: 'La, safi khliha, ghadi nstennaha.'. Sara: "Ghir men 3iniko! J'ai bien pris en compte votre souhait de ne pas annuler la commande SE-100006."
- **human-darija-01#1** 0.77 : reply language does not match the customer's. Customer: 'Bghit nhder m3a chi wahed men service client, machi robot.'. Sara: 'Ma tkellekhlich, je comprends parfaitement. Un conseiller ShopEasy va vous rappeler dans les prochaines 24 heures.'
