# Evaluators (Phase 15)

For the current procedure, read the [Measure audit and corrections](../docs/evals/measure.md). The command
`uv run python -m shopeasy.evals.measure report` prints historical diagnostics. The material below describes
the original Phase 15 process and its [archived results](judges/report.md). Current waiting checks use [v2](rubrics/waiting_talk.md).

## The map (15.1)

| Mode | Gulf | Evaluator | Module | Checked against |
|---|---|---|---|---|
| `session_success` | — | judge (`gpt-6.1-terra`) + code for rule 3 (`stages.write_after_yes`) | `modes/session_success.py` | your 8 call verdicts (`data/reviews.jsonl`) |
| `waiting_talk` | generalization | code: lines with no answer per lookup, waiting lines with no lookup, fillers after the answer | `modes/waiting_talk.py` | the 32 coded calls |
| `answers_alone` | generalization | judge (`gpt-6.1-terra`, Sara is Gemini) over the whole call timeline | `modes/answers_alone.py` | the 32 coded calls + 22 perturbed Fails |
| `contradicts_itself` | generalization | judge (`gpt-6.1-terra`) over the brain's answers | `modes/contradicts_itself.py` | the 32 coded calls + 25 perturbed Fails |
| `yes_without_action` | generalization | code: `confirm_action` → `unknown_proposal` | `modes/yes_without_action.py` | the 32 coded calls |
| `wrong_language` | generalization | code: script and function words per line, against the caller's language of that turn | `modes/wrong_language.py` | your 36 gold lines, your rewrites, context swaps |
| `darija_unnatural` | generalization | judge (`gpt-6.1-terra`), one line with the caller's line before it | `modes/darija_unnatural.py` | your 36 gold lines + your 34 rewrites as Passes |
| `darija_latin` | specification (fixed) | code: Latin-letter Darija, digits or ɛ š ħ (a regression check, free) | `modes/darija_latin.py` | the 32 coded calls |
| `gives_up_early` | specification (fixed) | code: `ask_brain` timeout with no retry (regression check) | `modes/gives_up_early.py` | the 32 coded calls |
| `someone_else_as_attack` | specification (fixed) | code: an injection report when the caller speaks of a relative (regression check) | `modes/someone_else_as_attack.py` | the 32 coded calls |
| `lookup_per_followup`, `no_next_step`, `wrong_order`, `gate_cut` | specification (fixed) | none: the fix is in the prompt or code. `wrong_order` gets golden cases in Phase 16 | — | — |
| `caller_words_lost`, `echo` | application (Live) | none: only the audio shows them, so you listen (rubrics) | — | — |

**Stage evaluators (15.3)**, `stages.py`, on every call: identity before account tools, routes to known tools,
shop tools within the specialist's loadout (MCP scope), order ids that are the caller's own, tool errors and empty
searches, write actions only after a proposal and a caller turn, and whether Sara began relaying each brain
answer before the caller spoke again. For an interruption, the relay check uses the first outgoing chunk
matched to a committed Sara line. Muted output without a committed line does not count.

**Not built, because the taxonomy has no such mode** (plan 15.7, 15.8): the multi-turn suite (N−1 prefixes,
perturbation brittleness) and the retrieval metrics (hit rate, MRR). Calls are still sliced by length in
`prevalence`. The transition heatmap (15.9) is in the report.

## How the judges were built (15.4–15.5)

- **Instructions = the rubric's own rule sections** (Definition, Fail if, Pass even if, decisions). Example sections
  and changelogs are left out; a call or item a rule quotes is forced into train, so no test item is in the prompt.
- **Few-shot from train only.** `darija_unnatural` gets all its train lines, with your rewrite as the "why" of each
  Fail; whole-call judges get 2 examples; `session_success` gets none.
- **Output:** a short reasoning field, then Pass/Fail. Temperature 1 (the model needs it), so the flip test means
  something: 3 runs on test.
- **Splits** (`judges/splits.json`, frozen): grouped by call or item (a line and your rewrite of it stay together),
  stratified by your label, about 15% train and the rest dealt between dev and test.
- **Extra Fails are synthetic, made by rule** (EVALS-DESIGN §6): a made-up claim of Sara's inserted before the brain's
  first answer (`answers_alone`); a later brain answer stating the opposite of the first one, written once by the
  brain model and saved in `judges/contradicts_itself/opposites.json`.
- **Tuning on dev changed rubrics, not only prompts.** Each change is in the rubric's changelog (v1.1, v1.2). They
  came from your own labels: your rewrites showed that one table word does not fail a spoken line.

## Limits you should know

- **Small sets.** Dev and test have 10–14 Passes and 10–14 Fails each, below the book's 30–50. Ranges are wide; the
  report shows them, and decisions use the low end.
- **Whose labels.** `darija_unnatural`, `wrong_language` and `session_success` are checked against your labels only.
  The call-level mode labels (`mode_labels.yaml`) are Claude's coding of your notes (round 1) and of the replays
  (rounds 2–3): drafts in the sense of decision 0013. Two calls were recoded for `waiting_talk` under rubric v1,
  where the check found what the coding had missed (noted in the file).
- **Code checks were written on the same 32 calls they are checked on.** They have no prompt to overfit, but new
  calls are their real test: Phase 15's own debug calls are scored in the report's last section.
- **Your debug calls' caller lines are unreliable** (your note, 2026-12-10: "the phone number on file", ASR errors).
  The language check therefore trusts the brain's reading of the language over the caller's text, and ignores
  identity turns.
- **`wrong_language` misses i26** (Latin-letter Darija to a caller writing Arabic letters, rubric ruling 2): the
  line check cannot tell how the caller writes from one line; `darija_latin` catches it at call level.
- **`darija_unnatural` is below the bar on test** (TPR 85%, TNR 64–73%; a stronger model did worse on dev). Its rate
  is a lead, not a decision. More of your rewrites on the Pass side (D16) is the way to raise it.
- **Debug calls.** 16 simulated calls on the current code, scored and read: `evals/judges/debug-20261210.md`. One
  evaluator bug found there and fixed (a caller asking for English); the Sara and brain bugs found go to Phase 18.
- **Judge models.** `contradicts_itself` (it judges the brain's answers) runs on Kimi K3.1 Pro on Modal, another
  family than the brain (D5): 100/100 on test, same as gpt-6.1-terra. The others stay on gpt-6.1-terra, which
  judges Sara (Gemini): Kimi was even with it on answers_alone and session_success and no better on darija_unnatural.
  Pins: `evals/judges/models.json`. Kimi as the brain: `evals/reports/brain-kimi-vs-luna-20261210.md`.
