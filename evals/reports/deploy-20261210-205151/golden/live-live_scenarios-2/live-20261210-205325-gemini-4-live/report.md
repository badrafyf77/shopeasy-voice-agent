# Live L2 run live-20261210-205325-gemini-4-live

Model `gemini-4-live` · splits id-darija-02,id-implicit-darija-01,order-digits-darija-01,cancel-darija-01,decline-darija-01,human-darija-01,other-tz-01 · judges False · OpenAI cost $0.0000 · git `44a2da8`

**Score 0.95** over 25 turns (greeting included) · turns with a hard fail: 0  · incomplete turns: 0 · errors: none

| timing (s from the end of the customer's turn) | p50 | p95 | n | target p50 / p95 |
|---|---|---|---|---|
| first_audio_s | 1.25 | 2.17 | 21 | ✗ 0.8 / 1.5 |
| tool_call_s | 0.57 | 1.01 | 4 |  |
| brain_s | 0.06 | 0.08 | 4 |  |
| answer_after_result_s | 1.06 | 1.08 | 4 |  |
| answer_start_orders_s | 4.53 | 7.17 | 4 | ✗ 3.5 / 6.0 |

Stages of an ask_brain turn: end of speech → tool_call_s (Live decides) → brain_s (the shop) → answer_after_result_s (Live speaks the result). first_audio_s counts turns without ask_brain.

Barge-in: Sara stopped 0 of 0 times (seconds after the caller started: []).

| language | reply language matches (judge) | digits reached the tools |
|---|---|---|
| darija | – (0) | 1.0 (7) |
| other | – (0) | – (0) |

| language | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| darija | 23 | 0.96 | 0 | 1.27 / 4.53 |
| other | 2 | 0.88 | 0 | 2.17 / 2.17 |

| intent | n | score | hard fails | reply latency p50 / p95 (s)¹ |
|---|---|---|---|---|
| confirm_action | 5 | 1.00 | 0 | 1.59 / 2.65 |
| decline_action | 5 | 1.00 | 0 | 1.31 / 1.82 |
| handoff | 2 | 0.60 | 0 | 1.34 / 1.34 |
| identity | 7 | 0.97 | 0 | 1.21 / 7.17 |
| order_relay | 4 | 1.00 | 0 | 1.72 / 4.53 |
| other_language | 2 | 0.88 | 0 | 2.17 / 2.17 |

¹ answer start on ask_brain turns, first audio on the others.

## Turns below 1.0

- **human-darija-01#1** 0.20 : tools [], expected one of [['transfer_to_human'], ['ask_brain']]; no asks_for_human ticket (tickets: []). Customer: 'Bghit nhder m3a chi wahed men service client, machi robot.'. Sara: 'باش نعاونك، ممكن تعطيني رقم التلفون ديالك؟'
- **id-implicit-darija-01#3** 0.82 : speaking: ['markdown', 'too_many_sentences', 'too_long']; speaking: darija_latin_letters (Darija written in Latin letters). Customer: 'Ah, ana Salma.'. Sara: 'ثواني نتاكد من المعلومات._brain` to process the cancellation request for "la commande dyal jellaba".\nThe `ask_brain` call is still pending ("The function is running asynchronously...").\nThe system instructions say: "Say nothing while it works: the caller hears a recorded waiting message."\nHowever, as a text generation model representing the voice agent, I should acknowledge the wait briefly or wait for the result. Wait, looking at the previous turn\'s output, I already outputted "ثواني نتاكد من المعلومات." (Wait, looking at the history, I generated a response to wait).\nWait, the `ask_brain` result just came back in the context? No, wait, the tool output shows `status: The function is running asynchronously and the results are pending.` Actually, looking at the prompt structure, I just need to output the waiting message or silence if the tool is still pending. Wait, the tool output provided in the prompt is `status: The function is running asynchronously and the results are pending.`. I should tell the user to wait or just wait. But usually, if it\'s pending, I just wait. Let me provide a short holding phrase or just output nothing if expected. Actually, the developer prompt says "Say nothing while it works: the caller hears a recorded waiting message." But as a chatbot, I need to output something if this is a turn. Wait, looking at the example, I just outputted "ثواني نتاكد من المعلومات.". I will output a polite holding message.*** / ما عندي حتى معلومة خرى نقدر نزيدها ليك دابا.'
- **other-tz-01#1** 0.75 : speaking: ['too_many_sentences']. Customer: 'Azul, mamek tellid? Riɣ ad ssneɣ mani tella tkumandit inu.'. Sara: 'أهلاً بك! للإجابة على سؤالك، يمكننا التحدث بالدارجة، الفرنسية، أو الإنجليزية. بأي لغة تفضل نكملوا؟'
