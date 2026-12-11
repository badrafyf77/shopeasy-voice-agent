# Live L2 run live-20261210-205455-gemini-4-live

Model `gemini-4-live` · splits id-darija-02,id-implicit-darija-01,order-digits-darija-01,cancel-darija-01,decline-darija-01,human-darija-01,other-tz-01 · judges False · OpenAI cost $0.0000 · git `44a2da8`

**Score 0.93** over 25 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.17 | 1.79 | 21 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.47 | 1.5 | 4 |  |
| brain_s | 0.06 | 0.1 | 4 |  |
| answer_after_result_s | 1.02 | 1.3 | 4 |  |
| answer_start_orders_s | 4.05 | 4.52 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | – (0) | 1.0 (7) |
| other | – (0) | – (0) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 23 | 0.94 | 0 | 1.2 / 4.05 |
| other | 2 | 0.88 | 0 | 1.16 / 1.16 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 5 | 1.00 | 0 | 1.27 / 1.83 |
| decline_action | 5 | 1.00 | 0 | 1.23 / 4.52 |
| handoff | 2 | 1.00 | 0 | 1.14 / 1.14 |
| identity | 7 | 0.79 | 0 | 1.19 / 2.87 |
| order_relay | 4 | 1.00 | 0 | 1.79 / 4.05 |
| other_language | 2 | 0.88 | 0 | 1.16 / 1.16 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **id-implicit-darija-01#2** 0.33 : tools ['ask_brain', 'confirm_identity'], expected one of [[], ['verify_customer']]. Customer: 'Momkin nlghi la commande dyal jellaba?'. Sara: 'ما عندي حتى معلومة جديدة على هادشي دابا.'
- **id-implicit-darija-01#3** 0.20 : tools [], expected one of [['confirm_identity'], ['ask_brain', 'confirm_identity']]. Customer: 'Ah, ana Salma.'. Sara: 'راك ديجا مأكدة الهوية ديالك 아, وكنتسناو معلومات على طلب الإلغاء. إلا بغيتي، نقدر نخلي حد يعاود يعيط ليك.'
- **other-tz-01#1** 0.75 : speaking: ['too_many_sentences']. Customer: 'Azul, mamek tellid? Riɣ ad ssneɣ mani tella tkumandit inu.'. Sara: 'إيوزول! مرحبا بيك. باش نعرف فين كاينين الكوماندات ديالك، ممكن تعطيني رقم التلفون ديالك؟'
