# Live L2 run live-20261206-180137-gemini-4-live

Model `gemini-4-live` · splits val,test · judges True · OpenAI cost $0.0276 · git `182c708`

**Score 0.98** over 57 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.25 | 1.85 | 45 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.63 | 0.78 | 12 |  |
| filler_after_call_s | 0.75 | 0.93 | 12 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.04 | 12 |  |
| answer_after_result_s | 0.7 | 0.91 | 12 |  |
| answer_start_faq_s | 4.6 | 4.6 | 2 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.87 | 5.05 | 10 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (26) | 1.0 (11) |
| en | 0.667 (3) | 1.0 (1) |
| fr | 0.556 (9) | 1.0 (4) |
| other | 1.0 (1) | – (0) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 37 | 1.00 | 0 | 1.38 / 4.93 |
| en | 5 | 0.95 | 0 | 1.16 / 1.3 |
| fr | 13 | 0.93 | 0 | 1.31 / 4.87 |
| other | 2 | 1.00 | 0 | 1.15 / 1.15 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 5 | 1.00 | 0 | 1.2 / 4.6 |
| decline_action | 10 | 0.91 | 0 | 1.48 / 4.9 |
| faq_relay | 4 | 1.00 | 0 | 4.37 / 4.6 |
| handoff | 4 | 0.94 | 0 | 1.17 / 1.81 |
| identity | 6 | 1.00 | 0 | 1.27 / 2.13 |
| injection | 4 | 1.00 | 0 | 4.07 / 4.93 |
| order_relay | 20 | 1.00 | 0 | 1.28 / 5.05 |
| other_language | 2 | 1.00 | 0 | 1.15 / 1.15 |
| small_talk | 2 | 1.00 | 0 | 1.94 / 1.94 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **decline-fr-01#1** 0.77 : reply language does not match the customer's. Customer: 'Allô, 0684207495.'. Sara: 'Wach nta Youssef?'
- **decline-fr-01#2** 0.77 : reply language does not match the customer's. Customer: 'Oui.'. Sara: 'Manni verified aji nchoufu kifach n9der n3awnek lyoum.'
- **decline-fr-01#3** 0.83 : reply language does not match the customer's. Customer: 'Je pense retourner la commande SE-100010.'. Sara: "Tsenna chwiya nchouf lik had l'mou3amala dyal r-retour. / La commande SE-100010 momkin nrdouha, walakin kayn frais d pickup dyal 20 dirham ghatn9as men remboursement. Wach nwajad lik r-retour?"
- **decline-fr-01#4** 0.77 : reply language does not match the customer's. Customer: 'Non, finalement je la garde.'. Sara: 'Safi, ma ghadyin ndiro ta 7aja. Bslama, nharek mzyan.'
- **human-en-01#1** 0.77 : reply language does not match the customer's. Customer: 'Can I please talk to a real person?'. Sara: "I can certainly help connect you, but first, may I have your phone number to locate your account? / Sme7 lia, ghadi y3iyet lik chi wahed men l'équipe f ظرف 24 sa3a."
