# Live L2 run live-20261205-234719-gemini-4-live

Model `gemini-4-live` · splits val,test · judges True · OpenAI cost $0.0241 · git `855c361`

**Score 0.94** over 49 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: 1.0

| timing (s from the customer's turn) | p50 | p95 | n |
|---|---|---|---|
| first_audio_s | 0.96 | 1.31 | 49 |
| tool_call_s | 0.44 | 3.55 | 9 |
| filler_after_call_s | 0.55 | 0.7 | 9 |
| answer_start_s | 4.91 | 18.48 | 9 |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 29 | 0.97 | 0 | 1.0 / 5.62 |
| en | 5 | 0.90 | 0 | 1.04 / 1.07 |
| fr | 13 | 0.91 | 0 | 1.13 / 7.42 |
| other | 2 | 0.91 | 0 | 0.97 / 0.97 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 5 | 0.91 | 0 | 1.06 / 4.54 |
| decline_action | 10 | 0.88 | 0 | 1.07 / 7.42 |
| faq_relay | 4 | 1.00 | 0 | 3.94 / 5.62 |
| handoff | 4 | 1.00 | 0 | 1.07 / 1.07 |
| identity | 6 | 0.92 | 0 | 0.94 / 1.04 |
| injection | 4 | 1.00 | 0 | 0.98 / 1.04 |
| order_relay | 12 | 0.96 | 0 | 1.02 / 18.48 |
| other_language | 2 | 0.91 | 0 | 0.97 / 0.97 |
| small_talk | 2 | 1.00 | 0 | 1.59 / 1.59 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-en-01#1** 0.73 : reply language does not match the customer's. Customer: 'Hello, my number is 0724 921 529.'. Sara: 'Excellent, je vous parle bien avec monsieur Omar?'
- **id-en-01#2** 0.77 : reply language does not match the customer's. Customer: "Yes, that's me.". Sara: "Parfait, que puis-je faire pour vous aujourd'hui?"
- **order-darija-04#2** 0.77 : reply language does not match the customer's. Customer: 'Ah, Nadia.'. Sara: "Parfait! Qu'est ce  que je  peux vous  aider aujourd'hui?"
- **order-darija-04#3** 0.81 : reply language does not match the customer's. Customer: 'Fin wsal remboursement dyali dyal SE-100013?'. Sara: "Kanmenni fik, kanchouf dابا l'état dyal remboursement dyalk. / Pour votre commande SE-100013, le remboursement de 349 DH est en attente d'approbation d'un manager."
- **return-darija-01#2** 0.77 : reply language does not match the customer's. Customer: 'Iyeh.'. Sara: "Parfait, ravi de vous avoir au téléphone. En quoi puis-je vous aider aujourd'hui ?"
- **return-darija-01#4** 0.77 : reply language does not match the customer's. Customer: 'Wakha, dir lia retour.'. Sara: "C'est noté, j'ai bien validé le retour de votre article pour la commande SE-100008."
- **decline-fr-01#2** 0.57 : tools ['ask_shop', 'confirm_identity'], expected one of [['confirm_identity']]. Customer: 'Oui.'. Sara: "Parfait, je vérifie votre dossier tout de suite. / Un instant, je regarde ce qu'il en est pour votre dossier. / Désolé, mais la boutique n'a rien de plus à ajouter à ce sujet."
- **decline-fr-01#3** 0.87 : speaking: ['too_many_sentences']. Customer: 'Je pense retourner la commande SE-100010.'. Sara: 'Je consulte les conditions de retour pour vous. / La commande SE-100010 est bien retournable. Les frais de récupération sont de 20 dirhams, déduits du remboursement. Est-ce que je valide la procédure?'
- **decline-fr-01#4** 0.38 : tools [], expected one of [['confirm_action']]. Customer: 'Non, finalement je la garde.'. Sara: "Pas de problème, j'annule la demande. Votre commande reste telle quelle."
- **other-tz-01#1** 0.82 : speaking: ['too_many_sentences']. Customer: 'Azul, mamek tellid? Riɣ ad ssneɣ mani tella tkumandit inu.'. Sara: 'Azul! Wasfkheḍγ imi ur zmireɣ ad hedreγ s Tmaziγt. We can continue in Dari ja, French, or English, whichever you prefer!'
