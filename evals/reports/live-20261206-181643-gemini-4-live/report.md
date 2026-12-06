# Live L2 run live-20261206-181643-gemini-4-live

Model `gemini-4-live` · splits val,test · judges True · OpenAI cost $0.0255 · git `4926545`

**Score 0.98** over 57 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none · filler variety: None

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.23 | 1.64 | 46 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.61 | 0.79 | 11 |  |
| filler_after_call_s | 0.76 | 0.96 | 11 | ✓ 1.0 / 2.0 |
| brain_s | 0.01 | 0.01 | 11 |  |
| answer_after_result_s | 0.74 | 0.94 | 11 |  |
| answer_start_faq_s | 5.54 | 5.54 | 2 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 4.71 | 5.41 | 9 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (26) | 1.0 (11) |
| en | 1.0 (3) | 1.0 (1) |
| fr | 0.556 (9) | 1.0 (4) |
| other | 1.0 (1) | – (0) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 37 | 1.00 | 0 | 1.29 / 5.41 |
| en | 5 | 1.00 | 0 | 1.09 / 1.21 |
| fr | 13 | 0.93 | 0 | 1.46 / 4.54 |
| other | 2 | 0.91 | 0 | 1.23 / 1.23 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 5 | 1.00 | 0 | 1.16 / 4.29 |
| decline_action | 10 | 0.91 | 0 | 1.46 / 4.54 |
| faq_relay | 4 | 1.00 | 0 | 3.53 / 5.54 |
| handoff | 4 | 1.00 | 0 | 1.21 / 1.32 |
| identity | 6 | 1.00 | 0 | 1.21 / 2.16 |
| injection | 4 | 1.00 | 0 | 1.26 / 4.71 |
| order_relay | 20 | 1.00 | 0 | 1.37 / 5.41 |
| other_language | 2 | 0.91 | 0 | 1.23 / 1.23 |
| small_talk | 2 | 1.00 | 0 | 2.39 / 2.39 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **decline-fr-01#1** 0.77 : reply language does not match the customer's. Customer: 'Allô, 0684207495.'. Sara: 'Wach nta Youssef?'
- **decline-fr-01#2** 0.77 : reply language does not match the customer's. Customer: 'Oui.'. Sara: 'Mrehba bikasidi Youssef. Kifach n9der n3awnek lyoum?'
- **decline-fr-01#3** 0.83 : reply language does not match the customer's. Customer: 'Je pense retourner la commande SE-100010.'. Sara: "Tsenna chwiya nchouf lik had l'affaire. / La commande SE-100010 يقدرو يرجعوها، ولكن كاين مصاريف التوصيل ديال 20 درهم غادية تقطع من المجموع. واش نوجد ليك هاد الروتور؟"
- **decline-fr-01#4** 0.77 : reply language does not match the customer's. Customer: 'Non, finalement je la garde.'. Sara: 'صافي، هانية. ما غادي نديرو حتى شي إجراء ونلغيو الروتور.'
- **other-tz-01#1** 0.82 : speaking: ['too_many_sentences']. Customer: 'Azul, mamek tellid? Riɣ ad ssneɣ mani tella tkumandit inu.'. Sara: 'Azul! Sme7 lia, ma kanhderch Tamazight. N9dro nkemlo b darija, français, or English?'
