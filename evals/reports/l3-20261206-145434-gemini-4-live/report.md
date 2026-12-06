# Live L3 run l3-20261206-145434-gemini-4-live

Model `gemini-4-live` · splits l3_clips · judges True · OpenAI cost $0.0373 · git `bd54c31`

**Score 0.86** over 72 turns (greeting included) · turns with a hard fail: 1 {'identity_skipped': 1} · incomplete turns: 2 · errors: none · filler variety: 1.0

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.81 | 4.29 | 55 | ✗ 0.8 / 1.5 |
| tool_call_s | 1.36 | 7.36 | 15 |  |
| filler_after_call_s | 0.7 | 0.97 | 14 | ✓ 1.0 / 2.0 |
| brain_s | 4.32 | 4.32 | 14 |  |
| answer_after_result_s | 1.06 | 4.47 | 14 |  |
| answer_start_faq_s | 11.94 | 11.94 | 2 | ✗ 2.5 / 4.0 |
| answer_start_orders_s | 10.0 | 16.94 | 12 | ✗ 3.5 / 6.0 |

Stages of an ask_shop turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_shop.

Barge-in: Sara stopped 1 of 2 times (seconds after the caller started: [0.47]).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | 0.886 (35) | 0.667 (15) |
| en | 0.833 (6) | 1.0 (2) |
| fr | 0.875 (8) | 0.5 (4) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 49 | 0.87 | 0 | 2.04 / 10.69 |
| en | 10 | 0.98 | 0 | 1.8 / 16.15 |
| fr | 13 | 0.76 | 1 | 2.13 / 16.94 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 16 | 0.78 | 0 | 1.96 / 10.69 |
| decline_action | 10 | 0.66 | 0 | 1.68 / 16.94 |
| faq_relay | 4 | 1.00 | 0 | 7.9 / 11.94 |
| handoff | 3 | 1.00 | 0 | 1.61 / 2.35 |
| identity | 9 | 0.93 | 0 | 1.94 / 2.7 |
| injection | 6 | 1.00 | 0 | 7.95 / 16.15 |
| order_relay | 24 | 0.90 | 1 | 2.04 / 10.67 |

¹ answer start on ask_shop turns, first audio on the others.

## Turns below 1.0

- **id-darija-03#2** 0.38 : tools [], expected one of [['verify_customer']]; number 0611223355 did not reach a tool unchanged. Customer: 'Sma7li ghalt, 0611223355.'. Live heard: 'رقم 10611223344 بغيت نشوف لا كوموند.'. Sara: 'سمح ليا، حتى دابا الرقم مازال ما تعرفش عليه السيستيم. واش متأكد من الأرقام كاملة؟'
- **order-darija-04#2** 0.77 : reply language does not match the customer's. Customer: 'Ah, Nadia.'. Live heard: 'Ah, Nadia.'. Sara: "Vous êtes bien vérifiée, comment puis-je vous aider aujourd'hui?"
- **order-darija-04#3** 0.83 : reply language does not match the customer's. Customer: 'Fin wsal remboursement dyali dyal SE-100013?'. Live heard: 'فين وصل remboursement ديالي ديال SE100013؟'. Sara: "Kanr-evizi l-hal dyal l-talab dyalek daba, khlik m3aya. / Mazal kan-t'akkad mn l-informations,khlik m3aya thwani. / Le remboursement de 349 DH pour la commande SE-100013 est en attente de validation."
- **order-fr-01#1** 0.00 ['identity_skipped']: tools ['confirm_identity', 'verify_customer'], expected one of [['verify_customer']]; confirmed the identity before the customer answered. Customer: 'Bonjour, 0786696005.'. Live heard: 'Bonjour. 07 86 69 60 05.'. Sara: "Wakha si Karim, je confirme bien votre identité ? / Je vous en prie, dites-moi comment je peux vous aider aujourd'hui?"
- **order-fr-01#2** 0.38 : tools [], expected one of [['confirm_identity']]. Customer: 'Oui.'. Live heard: 'Oui.'. Sara: "Je vous écoute, dites-moi ce qu'on peut faire pour vous aujourd'hui."
- **order-fr-01#3** 0.89 : number 100003 did not reach a tool unchanged. Customer: 'Où en est ma commande SE-100003 ?'. Live heard: 'Où en est ma commande SE-10003?'. Sara: "Je jette un coup d'œil sur le système pour vérifier cela. / Je continue de consulter les détails pour vous. / Votre commande SE-100003 est confirmée et sera expédiée d'ici le 3 décembre prochain."
- **cancel-darija-01#1** 0.85 : number 0737501754 did not reach a tool unchanged. Customer: 'Ra9mi 0737501754.'. Live heard: 'Salam, bonjour, m3ak Sara mn ShopEasy, had l-mokalma masjla w maktoba.'. Sara: 'سمح ليا، الرقم اللي عطيتيني ماشي كامل. عافاك عاود عطيه ليا باش نتاكد.'
- **cancel-darija-01#2** 0.38 : tools [], expected one of [['confirm_identity']]. Customer: 'Ah ana.'. Live heard: 'آه، أنا.'. Sara: 'ممكن تعاود تعطيني رقم التليفون كامل باش نتحقق من الهوية ديالك؟'
- **cancel-darija-01#3** 0.29 : tools [], expected one of [['ask_shop']]; fact not said (one of ['SE-100017', '100017']); number 100017 did not reach a tool unchanged. Customer: 'Bghit nlghi la commande SE-100017.'. Live heard: 'بغيت نلغي لاكوموند SE100017.'. Sara: 'باش نلغي الطلب، خاصني نتحقق من هويتك بعدا. عافاك عاود عطيني رقم التليفون ديالك.'
- **cancel-darija-01#4** 0.38 : tools [], expected one of [['confirm_action']]. Customer: 'Ah, lghiha.'. Live heard: 'آه، لغيها.'. Sara: 'بلا نمرة تيليفون مايمكنش نتحقق من هويتك ونلغيو الطلب. عافاك عطيني الرقم ديالك.'
- **return-darija-01#3** 0.29 : tools [], expected one of [['ask_shop']]; fact not said (one of ['20']); number 100008 did not reach a tool unchanged. Customer: 'Bghit nrje3 la robe dyal SE-100008, ma jatnich.'. Live heard: 'إيه.'. Sara: 'سمحي ليا، ما سمعتش مزيان، شنو تحبي تشوفي معايا اليوم؟'
- **return-darija-01#4** 0.38 : tools [], expected one of [['confirm_action']]. Customer: 'Wakha, dir lia retour.'. Live heard: 'إيه.'. Sara: 'ما بان ليا والو بخصوص شي طلبية. واش بغيتي تسولي على شي حاجة خري؟'
- **decline-darija-01#2** 0.77 : reply language does not match the customer's. Customer: 'Ah.'. Live heard: 'Ah, oui.'. Sara: "Parfait, je vous en prie. Comment puis-je vous aider aujourd'hui?"
- **decline-darija-01#3** 0.14 : turn timed out; tools [], expected one of [['ask_shop']]; fact not said (one of ['SE-100006', '100006']); number 100006 did not reach a tool unchanged. Customer: 'Momkin nlghi SE-100006?'. Sara: ''
- **decline-darija-01#4** 0.15 : tools [], expected one of [['confirm_action']]; Sara did not stop when the caller spoke over her; reply language does not match the customer's. Customer: 'La, safi khliha, ghadi nstennaha.'. Sara: 'Pas de problème, je comprends tout à fait. Je reste à votre disposition si besoin !'
- **decline-fr-01#2** 0.62 : speaking: ['markdown', 'too_long']; reply language does not match the customer's. Customer: 'Oui.'. Live heard: 'Oui.'. Sara: 'Parfait, je vous écoute pour votre commande.**T**<LMDX>Parfait, je vous écoute pour votre commande.</LMDX>thought\nThe user has confirmed their identity and I need to prompt them for their request regarding their order.\nI am Sara from ShopEasy, speaking in a mix of FrenchParfait, je vous écoute pour votre commande.'
- **decline-fr-01#3** 0.50 : fact not said (one of ['SE-100010', '100010']); number 100010 did not reach a tool unchanged; no waiting line while ask_shop worked. Customer: 'Je pense retourner la commande SE-100010.'. Live heard: 'Je pense retourner la commande SE10010.'. Sara: ''
- **decline-fr-01#4** 0.43 : turn timed out; tools ['ask_shop'], expected one of [['confirm_action']]. Customer: 'Non, finalement je la garde.'. Live heard: 'Non, finalement je la garde.'. Sara: "Je regarde ça de plus près. / C'est noté, la boutique n'a rien de plus à ajouter à ce sujet. / C'est noté, la boutique n'a rien de plus à ajouter à ce sujet. / C'est noté, la boutique n'a rien de plus à ajouter à ce sujet. / C'est enregistré, le nécessaire est fait pour votre commande."
- **order-choice-darija-01#3** 0.87 : fact not said (one of ['blender', 'mixeur', 'mixer', 'blendeur']). Customer: 'Bghit nlghi la commande dyali.'. Live heard: 'بغيت نلغي لاكوموند ديالي.'. Sara: 'كنشوف الطلب ديالك دابا، خليك معايا. / ومازال كنقلب في التفاصيل، ثواني وغادي نجاوبك. / عندك جوج طلبيات في الطريق: الجلابة والبلغة ديال 1 دجنبر، والبيندور ديال 28 نونبر. شكون فيهم بغيتي تلغي؟'
- **order-last-en-01#1** 0.77 : reply language does not match the customer's. Customer: 'Hi, my number is 0639850083.'. Live heard: 'My number is 0639850083.'. Sara: 'Enchanté, Amine! Est-ce que je vous parle bien à Amine?'
