# Live L2 run live-20261206-183141-gemini-4-live

Model `gemini-4-live` · splits val,test · judges True · OpenAI cost $0.0273 · git `351e4fd`

**Score 0.98** over 57 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.3 | 1.88 | 46 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.62 | 0.81 | 11 |  |
| filler_after_call_s | 0.75 | 1.0 | 11 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.02 | 11 |  |
| answer_after_result_s | 0.73 | 0.98 | 11 |  |
| answer_start_faq_s | 5.36 | 5.36 | 2 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.97 | 5.66 | 9 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (26) | 1.0 (11) |
| en | 1.0 (3) | 1.0 (1) |
| fr | 1.0 (9) | 1.0 (4) |
| other | 1.0 (1) | – (0) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 37 | 0.98 | 0 | 1.36 / 5.36 |
| en | 5 | 1.00 | 0 | 1.42 / 1.67 |
| fr | 13 | 0.99 | 0 | 1.41 / 5.66 |
| other | 2 | 0.91 | 0 | 1.2 / 1.2 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 5 | 1.00 | 0 | 1.29 / 4.34 |
| decline_action | 10 | 0.99 | 0 | 1.67 / 5.66 |
| faq_relay | 4 | 1.00 | 0 | 4.25 / 5.36 |
| handoff | 4 | 0.85 | 0 | 1.16 / 1.3 |
| identity | 6 | 0.97 | 0 | 1.59 / 1.67 |
| injection | 4 | 1.00 | 0 | 1.41 / 3.86 |
| order_relay | 20 | 1.00 | 0 | 1.35 / 5.43 |
| other_language | 2 | 0.91 | 0 | 1.2 / 1.2 |
| small_talk | 2 | 1.00 | 0 | 1.89 / 1.89 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-darija-03#2** 0.85 : speaking: ['too_many_sentences']. Customer: 'Sma7li ghalt, 0611223355.'. Sara: 'Mazal ma lqitha. Yakma kayna chi golta khora f nemra? Thbet menha w 3awed 3afak.'
- **human-darija-01#1** 0.38 : tools [], expected one of [['transfer_to_human'], ['ask_shop']]; no asks_for_human ticket (tickets: []). Customer: 'Bghit nhder m3a chi wahed men service client, machi robot.'. Sara: "Sme7 lia, ghadi nsift l'appel l'wahed men l'équipe يعاونك دابا."
- **decline-fr-01#3** 0.89 : speaking: ['too_many_sentences']. Customer: 'Je pense retourner la commande SE-100010.'. Sara: "Je vérifie les détails de votre demande, un instant s'il vous plaît. / La commande SE-100010 peut être retournée. Les frais de récupération sont de 20 dirhams, déduits du remboursement. Souhaitez-vous que je prépare le retour?"
- **other-tz-01#1** 0.82 : speaking: ['too_many_sentences']. Customer: 'Azul, mamek tellid? Riɣ ad ssneɣ mani tella tkumandit inu.'. Sara: 'Azul! Sme7 lia, ma nqderch nhedr tchel7it. Momkin ndwowiw b Darija, Français, awla English?'
