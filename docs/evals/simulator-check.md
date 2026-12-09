# Simulator check (plan 13.9, evals book ch6)

**Question:** do simulated callers behave like real ones, so that simulated calls can stand in for calls nobody makes?
The book warns that they are shorter and more cooperative.

**How (2026-12-09).** There are no friends' calls (13.2 changed), so the comparison is with your 8 reviewed calls.
Each call was replayed by a simulated caller with the same goal, the same facts and your way of talking
(`evals/datasets/replay_personas.yaml`, run `sim-20261209-205359`, real brain, Live in text). Measured from the
traces: `uv run python -m shopeasy.evals.prevalence` (last table), plus questions and words per call.

## Numbers

| | your calls | replays |
|---|---|---|
| customer turns per call | 8.0 | 4.9 |
| words per customer turn | 8.5 | 12.1 |
| call length (to the last line) | 164 s | 97 s |
| Sara cut off by the caller, per call | 0.5 | 0.0 |
| brain turns per call | 2.9 | 2.2 |

Per pair (turns, questions asked, words), your call → its replay:

| call | yours | replay |
|---|---|---|
| Omar, Phase 12 (order list, address) | 12 turns, 7 questions, 88 words | 4, 2, 37 |
| Karim, Phase 12 (return → cancel) | 9, 1, 72 | 5, 1, 51 |
| Reda, Phase 12 (why late) | 8, 6, 59 | 4, 4, 55 |
| G13 (brother) | 5, 0, 41 | 4, 1, 53 |
| G1 (late phone) | 7, 1, 37 | 5, 1, 39 |
| G4 (broken TV) | 10, 3, 88 | 5, 5, 65 |
| G5 (jeans) | 6, 0, 57 | 8, 4, 103 |
| G7 (refunds) | 7, 3, 95 | 4, 5, 66 |

## What differs

1. **Shorter, denser turns.** The simulated caller puts two or three questions in one turn ("why is it late? did
   you open a ticket? when will you answer me?"). You asked one thing at a time and waited. The replays need about
   40% fewer turns for the same goal.
2. **More cooperative.** The simulated caller gives its name and phone unasked (Nadia's replay) and never says
   "you're saying nonsense" or "whatever, just end the call". You did, twice, when Sara was vague. A simulated
   caller does not lose patience, so `answers_alone` costs it nothing.
3. **Part of the gap is Sara, not the caller.** Your calls were longer partly because Sara failed: "why?", "when?"
   and repeated questions after vague answers. G5 is the one replay longer than your call: the brain contradicted
   itself and the simulated caller kept insisting.
4. **No voice.** Text replays have no barge-in (0 vs 0.5 per call), no ASR mistakes and no echo, so
   `caller_words_lost`, `echo` and the cut greeting can only be found on real calls.
5. **Alike:** the language (Darija in Arabic letters with French words), the goals, giving the phone when asked
   and accepting a ticket.

## What follows

- **Use the simulator for brain and relay failures**: `answers_alone`, `waiting_talk`, `no_next_step`,
  `contradicts_itself`. It found the gate cut and the half-muted filler that your calls had hidden.
- **Do not use it for audio failures or patience.** Those need real calls (Phase 17 monitoring, or later calls).
- **Before trusting its rates:** the persona prompt could say "one question per turn; get annoyed and repeat
  yourself when an answer is vague; never give your phone before you are asked". That belongs to Phase 15, where
  the simulator becomes a measuring tool. Its prompt is not changed here.
