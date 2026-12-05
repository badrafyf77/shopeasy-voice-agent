# 0005: Live model choice: `gemini-4-live`, fallback `gemini-3.8-live`

- Status: **accepted** (Phase 5, task 5.8, 2026-12-05)
- Context: ARCHITECTURE §7 asks for the best Live model on Darija among three candidates, the second best as
  the fallback. All three connect with our key on API v1beta (decision 0004). Your key is on the free tier,
  so the Live runs cost nothing; only the OpenAI judges cost.

## How we compared
- Same code, same instruction, same 27 scripted scenarios (train + val of `evals/datasets/live_scenarios.yaml`,
  79 turns with the greetings; the locked test was not used for the choice). Typed turns (L2), shop mocked by
  fixtures, judges on (language match validated at 98% / Darija 95% against 40 labels, see below).
- Runs: `evals/reports/live-20261205-223152-<model>/` (rescored for free after four metric fixes found by
  reading the outputs; failure log).

| Model | Score | Turns with a hard fail | Darija | French | English | First audio p50 (s) | Tool call p50 (s) | Answer start p50 / p95 (s) | Turns timed out | Judges |
|---|---|---|---|---|---|---|---|---|---|---|
| `gemini-4-live` | **0.94** | **0** | **0.93** | 0.96 | 0.94 | 1.11 | 0.48 | 4.79 / 8.29 | 0 | $0.036 |
| `gemini-3.8-live` | 0.86 | 1 (`identity_skipped`) | 0.82 | 0.91 | 0.94 | 1.06 | 0.49 | 4.82 / 37.42 | 1 | $0.035 |
| `gemini-2.5-flash-native-audio-preview-12-2025` | 0.54 | 0 | 0.50 | 0.47 | 0.71 | 2.80 | 4.97 | 11.43 / 19.65 | 33 | $0.013 |

## Decision
- **Primary `gemini-4-live`**: best overall and on Darija, no hard fail on train + val, no stuck turns.
- **Fallback `gemini-3.8-live`**: same speed, weaker on Darija and confirmed an identity before the caller
  answered once (now blocked by code, see below). The switch to it on failure is Phase 10.1.
- `gemini-2.5-flash-native-audio` is out: on a third of the typed turns it only produced "thinking" text and
  never answered or called a tool, and it starts speaking 2.8 s after the customer. Caveat: we used its
  default thinking settings; we did not tune them.

## Found along the way (fixed in shared code)
- The model's thinking parts were forwarded to the browser as text (only 2.5 sends them): now dropped.
- Both 4 and 3.8 sometimes called `confirm_identity` in the same turn they read the name back, before the
  caller answered (`identity_skipped`, a hard fail). Code now refuses a confirm unless a customer turn came
  after the question: typed text counts at once; a spoken turn counts when its transcription arrives, and
  code waits up to `live.answer_wait_s` (2 s) because ADK says a tool call can arrive before the
  transcription. Sara gets `wait_for_answer` and nothing changes. The L2 metric still blames Sara for the
  early call. Not yet checked with real audio (Phase 8).

## Greeting (measured after the choice, train split only, `live-20261205-234155-gemini-4-live`)
The instruction said "greet in Darija and French in one short sentence"; the model often said a full French
sentence ("Je suis Sara de ShopEasy…", 7 of 18 calls). It now says what ARCHITECTURE specifies: one Darija
sentence opening with "Salam, bonjour". Result: 0 of 18 French greetings; Darija replies matched 10/19
(before: 11/19), so the greeting was **not** the cause of the language drift.

## Not decided here
- Language drift: `gemini-4-live` answers some Darija customers in French (judge: 20 of 30 Darija turns
  match, French 15/15). It is the top open item for Phase 9 (`optimize_anything` on the instruction against
  this metric), and must be checked on spoken Darija (Phase 8): typed Latin-script Darija is a weaker signal.
- Typed text is not speech: the ranking can change on audio (L3, Phase 8).
