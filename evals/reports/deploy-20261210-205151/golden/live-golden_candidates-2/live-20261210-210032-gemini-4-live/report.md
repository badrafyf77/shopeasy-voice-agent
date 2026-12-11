# Live L2 run live-20261210-210032-gemini-4-live

Model `gemini-4-live` · splits real-reda-followup-darija,real-omar-after-ticket-mixed · judges False · OpenAI cost $0.0000 · git `44a2da8`

**Score 0.92** over 11 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 1 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.48 | 1.73 | 6 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.66 | 6.91 | 5 |  |
| brain_s | 0.06 | 0.1 | 5 |  |
| answer_after_result_s | 0.96 | 1.06 | 5 |  |
| answer_start_orders_s | 4.83 | 8.39 | 5 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | – (0) | 1.0 (2) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 11 | 0.92 | 0 | 1.66 / 8.39 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| handoff | 5 | 0.86 | 0 | 1.66 / 7.71 |
| order_relay | 6 | 0.96 | 0 | 1.73 / 8.39 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **real-reda-followup-darija#2** 0.50 : turn timed out; fact not said (one of ['Redmi']). Customer: 'اه، أنا هو.'. Sara: 'تمام، دابا نقدر نعاونك. شنو حالة لا كوموند ديال التيليفون؟ / واحد اللحظة كنقلب على المعلومات.'
- **real-reda-followup-darija#4** 0.80 : no delivery_problem ticket (tickets: ['escalation']). Customer: 'واش فتحتي تذكير على هادشي هذا ولا غير كتهدوي دابا؟ واش غادي يعاود يعيط ليا شي حد؟'. Sara: 'فتحت دابا تذكير، وغادي يعيطلك شي حد من التيم في ظرف 24 ساعة.'
- **real-omar-after-ticket-mixed#3** 0.78 : speaking: ['too_many_sentences']. Customer: 'Tell me all my recent products, all my products that I have with you.'. Sara: "Sorry, I couldn't get your orders right now. A colleague will call you back. A person will call you back within 24 hours."
