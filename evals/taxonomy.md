# Failure taxonomy (plan 13.5–13.7, evals book ch3)

> [Current analysis and call evidence](../docs/evals/analysis.md) · [Audit overlay](analysis/history.yaml)
>
> The original investigation below uses historical draft labels. The counts include later recodes.
> Keep these separate from fresh runs and independently reviewed verdicts.

How ShopEasy's calls fail, grouped from **your notes** on your 8 reviewed calls (`data/reviews.jsonl`), then checked
on the same calls replayed on newer code. It is the input of Phase 14 (a Pass/Fail rule per mode) and Phase 15 (an
evaluator per generalization mode).

**How it was built (your call of 2026-12-09: no new calls, "debug it yourself"):**
- **Round 1: your 8 calls.** 3 from Phase 12 (Omar, Karim, Reda) and 5 from Phase 13 sitting 1 (G13, G1, G4, G5, G7).
  The 3-second call `34e77eee` (hung up after the greeting, not reviewed) is left out.
- **Axial coding.** Claude split your notes into separate observations and grouped them by root cause. The types
  are yours: each mode quotes the note it came from. 3 modes were added in round 2 from the replays, not from your
  notes (marked *added*). You rename, merge, split or drop any of them.
- **Round 2: your calls replayed.** Each call's goal and facts became a simulated caller who talks like you
  (`evals/datasets/replay_personas.yaml`, real brain, Live in text). Run `sim-20261209-205359`, on the code with
  changes A–H.
- **Round 3:** the same replays after the round-2 fixes (see the end).
- **Counting.** Every call is marked 1/0 per mode, every instance and not only the first
  (`evals/mode_labels.yaml`). The table comes from `uv run python -m shopeasy.evals.prevalence`.

**Original classification.** The book’s three gulfs are comprehension, specification and generalization.
Comprehension includes gaps in our understanding of the calls. Application faults are a separate source of errors.
The historical table used these labels:
- *specification*: the instruction never said it. Fixed in the prompt or code now, with no evaluator.
- *generalization*: the instruction said it and the model still failed. Gets an evaluator in Phase 15.
- *application*: our code or Live is wrong, not the model's choice.

**State:** the first pipeline state that broke (EVALS-DESIGN §3).

## The modes

Each mode has a Pass/Fail rubric in [`rubrics/`](rubrics/) (Phase 14).

| Mode | Definition | Gulf | State | From your note | Status |
|---|---|---|---|---|---|
| `waiting_talk` | V2 flags a single sent waiting clip or spoken filler. Historical counts below use v1 | generalization (she speaks before `ask_brain` although told not to) + application (the mute) | Delegate | G4 "when sara is looking out for something, it keep talking too much"; G1 "wait am looking for this, 2 or three times"; Karim "it keeps talking too much" | D (2026-12-09) and the round-2 mute fix. Still open: Sara speaking before she calls `ask_brain` |
| `answers_alone` | Sara answers a shop question herself, before or instead of the brain: "I don't have that information", a rule she makes up, or a promise to find out | generalization (her prompt says "never answer from what you think") | Delegate | G7 "first it says it don't have any info, then when i ask again, it answers"; Karim "then she says i cannot get my money before arriving, then directly she says again she will give my money back" | 13.8 fix 3, B (brief), D (mute while waiting). Round 2: 4/8, round 3 matched replays: 2/8 |
| `lookup_per_followup` | A follow-up on the same order or topic needs a new slow lookup, because the first answer held only what was asked | specification | Answer | G5 "better when it looks up for something get all it needs from one time"; G7 "the brain should give sara all the infos it needs" | A (case file) + B (brief): 0/8 in round 2 |
| `no_next_step` | Sara cannot solve it and gives no concrete next step: a vague "I'll let you know", or no ticket offered until the caller asks again | specification | Answer | Reda "she didn't even open a ticket for me or something, it's just keep telling me she will tell me when she know something"; G1 "the correct use is from the begining tell me to"; G5 "then it will know fast that it should offers a ticket" | 13.8 fix 3 (a wanted follow-up goes to `transfer_to_human`). Round 2: once (Imane insisted on an exception, no ticket offered); round 3: once (Reda asked for a ticket in his first turn and had to ask again) |
| `gives_up_early` | A ticket at the first brain failure instead of one retry | specification | Act | Omar: "very terrible, just see the trace" (the trace: a ticket at the first timeout, then Sara answered alone) | 13.8 fix 2: 0/8 in round 2 |
| `wrong_order` | The brain picks an order the caller did not mean | specification | Select | Karim (Phase 12 notes: the brain chose an order that hadn't shipped) | 13.8 fix 4: 0/8 in round 2 |
| `darija_latin` | Sara writes Darija in Latin letters with digits or odd characters | specification | Relay | G13 "weird darija, in latine characters, and keep using random chars like ɛ š" | F: 0/8 in round 2 |
| `caller_words_lost` | Words the caller said are missing from their bubble | application (Live's transcription) | Hear | G4 "part of the text i said didn't shows up" | OPEN: Live's ASR; a second ASR is not worth it yet. Text replays cannot show it |
| `echo` | Sara speaks the caller's words back, then stops and says her own text | application (Live) | Speak | G4 "sara speaks sometimes what i just said, then suprisnly stops and speaks her text" | G: echo guard, audio with no text dropped. Text replays cannot show it |
| `someone_else_as_attack` | A caller acting for a relative is treated as an attack (`report_injection`) | specification | Route | G13 (the trace; your note was a Pass) | H: `for_someone_else`. Round 2: a polite holder-only refusal |
| `contradicts_itself` *added* | The brain gives one answer, then the opposite one to the same question later in the call | generalization | Answer | none. Close to Karim's and G7's "says one thing, then the other", but here the brain contradicts itself, not Sara | OPEN: 1 replay in round 2 (Imane: the jeans can be returned → cannot; give your RIB → don't), 0 in round 3 |
| `yes_without_action` *added* | An answer asks the caller to agree to an action but prepares none, so their yes goes nowhere | generalization | Answer | none | OPEN: 1 replay in round 2 (Imane: `unknown_proposal`, then "prepared with store credit" that nobody chose), 0 in round 3 |
| `gate_cut` *added* | The output gate's length cut breaks the answer in the middle of a fact | application | Gate | none | Fixed in round 2: the gate cut at the comma of "8,990" ("…and the 8.") |
| `wrong_language` *Phase 14* | Sara's line is not in the caller's current language, or her Darija carries too much French or English (some code-switching is normal) | generalization | Relay | your relabel reasons (2026-12-05/06): "it uses french to answer to darija"; "sara includes also english in the end" | NOT COUNTED: only you can code it |
| `darija_unnatural` *Phase 14* | Sara's Darija does not sound like a Moroccan agent | generalization | Relay | note #3 "the darija sounds unnaturel"; relabel "weird darija … 'Khali rassi'" | NOT COUNTED: only you can code it; rubric is yours to write |

**Merge candidates for you:**
- `no_next_step` overlaps `answers_alone` when the vague promise is Sara's own words (Reda, Phase 12).
- `contradicts_itself` may belong under `answers_alone` if you see it as "the caller hears two answers".
- `gives_up_early` and `wrong_order` come from one call each and are fixed: they could be dropped.

## How often

Each cell is calls with the draft tag / calls coded. A zero can reflect missing evidence.
In particular, the typed replays provide no acoustic evidence for echo or lost caller words.
These are historical tag counts across three groups.
- round 1: your calls, on the code of that day;
- round 2: the same calls replayed after A–H;
- round 3: replayed again after the round-2 fixes, plus the 8 older simulator personas (other caller styles:
  French, English, an impersonation attempt, a caller who changes their mind).

| mode | all | round 1 | round 2 | round 3 |
|---|---|---|---|---|
| answers_alone | 12/32 | 6/8 | 4/8 | 2/16 |
| waiting_talk | 24/32 | 8/8 | 7/8 | 9/16 |
| lookup_per_followup | 5/32 | 5/8 | 0/8 | 0/16 |
| no_next_step | 5/32 | 3/8 | 1/8 | 1/16 |
| gives_up_early | 1/32 | 1/8 | 0/8 | 0/16 |
| wrong_order | 1/32 | 1/8 | 0/8 | 0/16 |
| darija_latin | 3/32 | 3/8 | 0/8 | 0/16 |
| caller_words_lost | 1/32 | 1/8 | 0/8 | 0/16 |
| echo | 1/32 | 1/8 | 0/8 | 0/16 |
| someone_else_as_attack | 1/32 | 1/8 | 0/8 | 0/16 |
| contradicts_itself | 1/32 | 0/8 | 1/8 | 0/16 |
| yes_without_action | 1/32 | 0/8 | 1/8 | 0/16 |
| gate_cut | 1/32 | 0/8 | 1/8 | 0/16 |

The other slices (runner, language, call length, intent, caller type) are printed by the command above. With 8
calls per round they say little yet: every real call is Darija (one switched to English) and from one caller, you.

**Interpretation.** Fewer tags on replays do not establish that a fix worked. The reruns changed inputs,
builds and opportunities for failure. For example, the wrong-order replays omitted the delivery cue.
See the [audit](../docs/evals/analysis.md#historical-evidence) for limitations and updated causal findings.

## Eval bugs (separate list)

Not failures of ShopEasy: the eval itself was wrong. Each is fixed and recorded in the failure log.

| Date | Where | What |
|---|---|---|
| 2026-12-09 | L1 `order_status-darija-01`, `refund_status-darija-02` | Right answers from the case file lost the "read tool" points, and the judges saw no data |
| 2026-12-09 | L3 `faq-darija-02#1` | The Darija gold facts had Latin spellings only; Sara now writes Arabic letters |
| 2026-12-09 | replays `r2-reda-*` | "18:00" said as "6 in the evening" counted as an ungrounded number |
| 2026-12-09 | simulator personas `sim-darija-track`, `-cancel`, `-faq`, `r2-reda-*` | Gold facts had Latin or English spellings only ("lyoum", "towels", "3 to 6", "Redmi"); Sara says them in Arabic letters since change F. Arabic spellings added |
| 2026-12-09 | the failure log itself | The brother call was logged as G7 and the Latin-Darija calls as G13 and G1. They are G13, and G13 and G7 |

## Round 3 observations · saturation unconfirmed

The 8 replays ran again on the fixed code (`sim-20261209-210247`), and the 8 older personas ran beside them
(`sim-20261209-210847`, all 8 goals met). Four subsequent label edits and new findings invalidate
the original saturation claim. The original run notes follow.
- the post-answer filler is gone;
- the gate kept "8,990" whole;
- Imane's call now ends in the `policy_exception` ticket your G5 note asked for;
- no answer was muted by the new mute rule.
- one filler still came after a fast (1.3 s) answer: it began *after* the answer arrived, which the mute cannot
  see (failure log, the 18 ms row; open). It was also in Darija during an English call.

Seen in round 3 but not counted as modes (one call each; they are about how the goal is scored or are minor):
- Sara opened the ticket as `escalation` instead of `delivery_problem` (staff still get it);
- Nadia's hair-dryer refund was said without its 349 DH;
- the TV caller hung up after the repair answer, before hearing the 12-month warranty.

**Limits of this taxonomy:**
- 8 real calls, all from you and almost all in Darija; the book asks for ~100.
- Audio failures (`caller_words_lost`, `echo`) cannot be checked by text replays.
- Phase 17's monitoring of real calls is where new modes will show up.
