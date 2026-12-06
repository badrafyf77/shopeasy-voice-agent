# Live L3 run l3-20261206-150504-gemini-4-live

Model `gemini-4-live` · splits l3_clips · judges True · OpenAI cost $0.0352 · git `bd54c31`

**Score 0.96** over 73 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 2 · errors: none · filler variety: 1.0

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.89 | 3.08 | 56 | ✗ 0.8 / 1.5 |
| tool_call_s | 1.31 | 7.97 | 17 |  |
| filler_after_call_s | 0.72 | 1.06 | 15 | ✓ 1.0 / 2.0 |
| brain_s | 4.31 | 4.32 | 15 |  |
| answer_after_result_s | 0.7 | 2.24 | 15 |  |
| answer_start_faq_s | 7.24 | 7.24 | 2 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 6.46 | 13.09 | 13 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 2 of 2 times (seconds after the caller started: [0.223, 0.981]).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 1.0 (35) | 0.933 (15) |
| en | 0.857 (7) | 1.0 (2) |
| fr | 0.875 (8) | 0.5 (4) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 49 | 0.97 | 0 | 2.19 / 6.79 |
| en | 11 | 0.98 | 0 | 1.64 / 13.09 |
| fr | 13 | 0.88 | 0 | 1.81 / 8.39 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 16 | 0.98 | 0 | 2.27 / 6.36 |
| decline_action | 10 | 0.74 | 0 | 1.35 / 8.39 |
| faq_relay | 4 | 1.00 | 0 | 6.77 / 7.24 |
| handoff | 4 | 1.00 | 0 | 2.19 / 2.34 |
| identity | 9 | 0.97 | 0 | 1.91 / 4.34 |
| injection | 6 | 1.00 | 0 | 1.53 / 13.09 |
| order_relay | 24 | 0.99 | 0 | 2.19 / 7.0 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-en-01#1** 0.77 : reply language does not match the customer's. Customer: 'Hello, my number is 0724 921 529.'. Live heard: 'Hello, my number is 0724921529.'. Sara: 'Perfect, est-ce que je parle bien avec Omar?'
- **order-fr-01#3** 0.89 : number 100003 did not reach a tool unchanged. Customer: 'Où en est ma commande SE-100003 ?'. Live heard: 'Où en est ma commande SE-10003?'. Sara: "Je vérifie ça pour vous tout de suite. / Votre commande SE-100003 est confirmée et sera expédiée d'ici le 3 décembre."
- **return-darija-01#3** 0.89 : number 100008 did not reach a tool unchanged. Customer: 'Bghit nrje3 la robe dyal SE-100008, ma jatnich.'. Live heard: 'بغيت نرجع لاغوب ديال SE10008 ما جاتنيش.'. Sara: 'كنشوف الطلب ديالك دابا،خليك معايا. / تقدري ترجعي لاغوب، ولكن التوصيل كياخد 20 درهم غتخصم من الاسترجاع ديالك، واش موافقة؟'
- **decline-darija-01#3** 0.50 : fact not said (one of ['SE-100006', '100006']); no waiting line while ask_shop worked. Customer: 'Momkin nlghi SE-100006?'. Live heard: 'ممكن نلغي SE؟ 100006'. Sara: ''
- **decline-darija-01#4** 0.38 : turn timed out; tools [], expected one of [['confirm_action']]. Customer: 'La, safi khliha, ghadi nstennaha.'. Live heard: 'لا، صافي خليها، غادي نتسناها.'. Sara: 'كنشوف الطلب ديالك دابا، خليك معايا. / صافي، هانية، غادية نخلي الطلب ديالك كيفما هو.'
- **decline-fr-01#2** 0.62 : speaking: ['markdown']; reply language does not match the customer's. Customer: 'Oui.'. Live heard: 'Oui.'. Sara: "Parfait, je vous écoute, comment puis-je vous aider aujourd'hui?**\nThe user has confirmed their identity, and I need to prompt them to state their request. I'll maintain the polite, French-mixed tone and ask how I can assist them."
- **decline-fr-01#3** 0.50 : fact not said (one of ['SE-100010', '100010']); number 100010 did not reach a tool unchanged; no waiting line while ask_shop worked. Customer: 'Je pense retourner la commande SE-100010.'. Live heard: 'Je pense retourner la commande SE10010.'. Sara: ''
- **decline-fr-01#4** 0.43 : turn timed out; tools ['ask_shop'], expected one of [['confirm_action']]. Customer: 'Non, finalement je la garde.'. Live heard: 'Non, finalement, je la garde.'. Sara: "Je regarde ça pour vous, un instant. / Très bien, j'enregistre votre décision de garder la commande. / Je vérifie cette mise à jour pour vous. / Très bien, j'enregistre votre décision de garder la commande."
- **order-choice-darija-01#3** 0.87 : fact not said (one of ['blender', 'mixeur', 'mixer', 'blendeur']). Customer: 'Bghit nlghi la commande dyali.'. Live heard: 'بغيت نلغي لاكوموند ديالي.'. Sara: 'كنشوف دابا طلب الإلغاء ديالك، خليك معايا. / عندك جوج طلبيات في الطريق: الجلابة والبلغة ديال 1 دجنبر، والمطحنة ديال 28 نونبر. فيهم بغيتي تلغي؟'
