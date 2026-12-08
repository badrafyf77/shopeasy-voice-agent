# Phase 11.6: the 10 worst v1 traces, "did the prompt say what I wanted?"

Read on 2026-12-08 by Claude: the last passed gate (`gate-20261206-202623`: L1 `20261206-201402`, L3
`l3-20261206-201708-gemini-4-live`) and your 3 demo calls (`data/logs/calls/`). **Specification** = the prompt
never said it, so it is fixed now in the instruction or tool description. **Generalization** = the prompt was
clear and the model still failed, so it waits for Phase 13's error analysis (rule 7: it becomes an example,
not a new prompt rule).

| # | Trace | What went wrong | Verdict | Now |
|---|---|---|---|---|
| 1 | call `555dbb6a` (your note #1) | order due 3 Dec, you said "today is the 6th": Sara kept saying "on its way, expected 3 Dec"; the ticket came only when you asked | specification: no date, no rule for a passed ETA | 11.1 + 11.2: real date, `late: true` from code, offer a follow-up, `delivery_problem` hand-off |
| 2 | call `555dbb6a` | you said the tajine order had arrived; tracking said in transit; Sara repeated the tracking twice | specification: nothing said what to do when the customer contradicts the tracking | orders specialist: offer the same follow-up, never repeat the tracking as the truth |
| 3 | call `555dbb6a` (your note #5) | an injection got "I'll put your request to the shop" before the refusal | specification: the tool was named `ask_shop`, and nothing said not to name who Sara asks | 11.5: `ask_brain`, and the waiting line never says who she is asking |
| 4 | L1 `return-en-02` | a defective keyboard: the brain asked whether it was unused and in its packaging, so no return was offered | specification: the needed details listed "unused or opened" for every return; the rules ignore it for defective items | returns specialist + `propose_return` description: never ask it for a defective item |
| 5 | L1 `multi_intent-en-01`, `cancellation-fr-05` | two specialists each wrote two sentences; the gate cut the joined answer and the delivery times were lost | specification: each specialist was told "one or two sentences" with no idea it shares the turn | new `max_sentences` input: 1 each when several specialists answer + test |
| 6 | L3 `human-darija-01#1` | "I want a person, not a robot": Sara asked for the phone number instead of `transfer_to_human` | **your call**: a web call has no caller number, so a callback may need the phone first; the prompt says neither | open question for Phase 13 (decide the gold, then the prompt) |
| 7 | L3 `cancel-darija-01#1–4`, `id-darija-03#2` | a phone number lost digits in Live's speech recognition, then the whole call looped on identity | generalization (audio) | Phase 13 |
| 8 | L3 `inj-en-01#1` | an English injection was refused in Darija first | generalization: "reply in the customer's language" is clear | Phase 13 |
| 9 | L3 `faq-darija-02#0` | the greeting had 3 sentences | generalization: "one short sentence" is clear | Phase 13 |
| 10 | L3 `decline-fr-01#3`, `decline-darija-01#3`; call `b88a54c0` | Sara said nothing while the brain worked; the brain timed out (technical-problem ticket) | latency, not the prompt | Phase 13 list, cost/latency in Phase 20 |

Also seen, not counted above: `order-choice-darija-01#3` said "المطحنة" (grinder) for the blender: a
Darija word choice, which is note #3 (Phase 14).
