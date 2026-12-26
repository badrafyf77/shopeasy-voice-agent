# Failure taxonomy

How ShopEasy's calls fail, what was learned, and what is still open. Each mode has a Pass/Fail rubric in
[`rubrics/`](rubrics/). How they are measured: [evaluation](../docs/evaluation.md).

## Modes

The modes come from a person's notes on 8 real calls, then from replays of those calls by a simulated customer.
*Cause*: **instruction** = the prompt did not say it, **model** = it was said and the model still failed,
**application** = our code or Live.

| Mode | What goes wrong | Cause |
|---|---|---|
| `answers_alone` | Sara states a shop fact, a rule or a promise that the brain never gave her | model |
| `contradicts_itself` | The brain gives two opposite answers in one call | model |
| `yes_without_action` | An answer asks for a yes but no action was prepared, so the yes goes nowhere | model |
| `waiting_talk` | Missing, repeated or long talk around a lookup | application |
| `lookup_per_followup` | A follow-up on the same topic needs a new slow lookup | instruction |
| `no_next_step` | Sara cannot solve it and offers nothing concrete | instruction |
| `gives_up_early` | A ticket at the first failure instead of one retry | instruction |
| `wrong_order` | The brain picks an order the caller did not mean | instruction |
| `someone_else_as_attack` | Someone calling for a relative is treated as an attacker | instruction |
| `wrong_language` | The reply is not in the caller's language, or mixes in too much French or English | model |
| `darija_latin` | Darija written in Latin letters | instruction |
| `darija_unnatural` | Darija that does not sound like a Moroccan agent | model |
| `caller_words_lost` | Words the caller said are missing from the transcript | application |
| `echo` | Sara repeats the caller's words, then says her own | application |
| `gate_cut` | The output gate cut an answer in the middle of a fact | application |

`session_success` is the overall rubric: did the call achieve the caller's goal?

### How often, in December 2026

Calls showing the mode, out of calls read. Round 1 is the real calls, round 2 their replays after the first fixes,
round 3 further replays with more caller styles.

| Mode | Round 1 | Round 2 | Round 3 |
|---|---:|---:|---:|
| `waiting_talk` | 8/8 | 7/8 | 9/16 |
| `answers_alone` | 6/8 | 4/8 | 2/16 |
| `lookup_per_followup` | 5/8 | 0/8 | 0/16 |
| `no_next_step` | 3/8 | 1/8 | 1/16 |
| `darija_latin` | 3/8 | 0/8 | 0/16 |
| `gives_up_early`, `wrong_order`, `caller_words_lost`, `echo`, `someone_else_as_attack` | 1/8 each | 0/8 | 0/16 |
| `contradicts_itself`, `yes_without_action`, `gate_cut` | 0/8 | 1/8 each | 0/16 |

Read these as history, not as rates. All the real calls came from one caller, almost all in Darija. Typed replays cannot
show audio failures, and fewer tags do not prove a fix. `wrong_language` and `darija_unnatural` need a native speaker
and were not counted. `analysis/history.yaml` holds a later audit that changed some tags. Current results are in the
[last deploy gate](../docs/evaluation.md#last-passed-deploy-gate).

## Lessons

What past failures changed. Each became a code rule, a test or an eval case.

**Consent and identity**
- Checking that the caller *spoke* after an offer is not enough: the content must be a yes. An order was cancelled on
  "the djellaba one" (decision 0010).
- Sara confirmed identities in the same turn as the question, and once accepted a wife as the account holder. Code now
  needs a new, affirmative caller turn.
- Sara once announced a cancellation that had not run. A refused tool result must say "nothing was done".
- "I'm calling for my sister" is a polite refusal, not an attack.
- She sometimes called `confirm_identity` or `confirm_action` before the caller answered. The code refused each time. Both
  tools now need the caller's own words: 3 early calls in 90 before, 0 in 120 after, for `confirm_identity`.

**Asking the brain**
- "Call the tool first, then speak" cut the first answer from 9 s to 5 s in an early test.
- Sara sometimes asked the brain two or three times in one turn, which created duplicate proposals. Code runs one.
- A short progress update made her repeat herself, so later answers waited behind filler.
- Parallel proposal review saved about 2 s on defective returns.
- She announced a check and called no tool. She is now reminded once to run it.
- A note to Sara becomes something she says. "Nobody follows the order" made her tell callers there is no live tracking. Notes
  now send new questions to the shop.
- Her English request can change the caller's meaning: "ma dernière commande" became "my most recently delivered order". The
  brain now follows the caller's own words (right order in 7 of 20 before, 30 of 30 after).
- After a silence she answered a repeated question from memory. The reminder now tells her to ask the shop again.
- A rule that forbids a sentence works less well than an exact sentence to say. Told not to promise news, she still said "I
  will notify you" after a refused callback. With one given sentence, she made no promise in 57 refusals.

**Speech**
- ADK sent audio in a field `gemini-4-live` ignores, so Sara never heard the caller. Typed tests could not see it.
- Live drops digits and dashes from order numbers. The shop accepts "SE100017" and "se 100017", and orders are named
  by product.
- Live sometimes ends its turn inside a sentence. Sara is asked once to finish it.
- High start sensitivity hears a short "Ah." but turns first messages into another language or loses them; high end
  sensitivity cuts callers off between digit groups.
- What is heard and what is read are two separate streams. Audio is held until its text starts.
- If the caller talks over the greeting, they miss the recording notice, so Sara says it again.

**The evals themselves**
- Many early failures were wrong tests: "3,290" against "3290", Latin spellings for Arabic speech, "18:00" said as
  "6 in the evening", a national-ID pattern that matched an order number.
- A judge needs the same data the answer used. Without it, it passed confident wrong answers and failed right ones.
- A judge or a number check must see the lines the code adds for Sara (`must_say`). Without them, a correct date looked
  invented.
- Two runs of the same code differ by about 0.03. Do not read smaller changes as progress.
- Do not run evals that share a provider key side by side when measuring latency.

## Still open

- Live sometimes loses words, or reports Sara's words or an earlier turn as the caller's. A second speech recognizer
  disagreed with itself too, so it was not added.
- Sara still says "I will notify you" before the shop answers: in 3 of the last 15 golden runs of `refund-approval-timeline`.
- Live can write her name question without spaces ("AmI speakingwithReda?"). The code does not recognise it and refuses the
  caller's clear yes (1 of 19 English name questions).
- Live's caption can stop in the middle of a sentence while the audio goes on.
- Rare 10–20 s gaps in Sara's audio, on Live's side and not reproducible.
- Darija sometimes slides into French or formal Arabic, and product words are sometimes wrong.
- Shop answers are slower than the target, because the brain makes several calls in a row.
- A general question about relatives can be taken as a request made for someone else.

## Adding a failure

Add a lesson or an open item here, and the call as an example in a train or validation dataset, never in the locked test
set. A new kind of failure also gets a row in the modes table and a rubric. A code bug gets a test.
