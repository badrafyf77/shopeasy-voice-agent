# Live (L2) baseline: Sara on `gemini-4-live`

Plan tasks 5.8–5.9, 2026-12-05. Model choice: decision 0005. How Live is wired: decision 0004.

## What was measured
- **Scripted L2** (34 scenarios, `evals/datasets/live_scenarios.yaml`, split by language, test locked):
  typed customer turns into real Gemini Live, the real code layer (identity, proposals, gate, monitor, call end),
  the brain and shop replaced by fixture answers. So it measures Sara alone. Code metrics + two judges.
- **Simulated customers** (8 personas, `evals/datasets/live_personas.yaml`): a DSPy customer (`gpt-6.1-terra`)
  talks to Sara over several turns, with the **real brain** and both MCP servers on a scratch copy of the shop.
  Scored on the goal (an action executed, a ticket, facts said, nothing forbidden) and every Live hard fail.
- **Real backend** (5.3): two typed calls over the `/live` WebSocket into the FastAPI app, with both MCP servers
  as separate processes and the real brain. Both worked (greeting, delegation, filler, the answer with the
  exact numbers, the call saved). No spoken call through the browser yet.

Reproduce (Live is free on the free tier; OpenAI judges and the simulator cost cents):

```bash
uv run python -m shopeasy.evals.live_run --model gemini-4-live --split val,test --judges
uv run python -m shopeasy.evals.simulator --model gemini-4-live --judges
```

## Baseline (final code, `git` of the run in each report)

| Set | Report | Score | Turns with a hard fail | Darija | French | English |
|---|---|---|---|---|---|---|
| val (9 calls, 27 turns) | `evals/reports/live-20261205-234719-gemini-4-live` | 0.93 | 0 | 0.97 | 0.83 | 1.00 |
| **locked test** (7 calls, 22 turns) | same run | **0.96** | **0** | 0.97 | 1.00 | 0.83 |
| simulated customers (8 calls) | `evals/reports/sim-20261205-234720-gemini-4-live` | goal **6/8** | 1 call (a transcription artifact, see below) | 3/5 | 2/2 | 1/1 |

Timings on val + test (seconds from the customer's turn; typed text, so no speech recognition time):

| | p50 | p95 |
|---|---|---|
| Sara's first audio | 0.96 | 1.31 |
| `ask_brain` called | 0.44 | 3.55 |
| filler starts after the call | 0.55 | 0.70 |
| answer starts (fixture brain, instant) | 4.91 | 18.48 |

Targets (ARCHITECTURE §3): first audio < 0.8 / 1.5 s → just above at p50; filler < 1.0 / 2.0 s → met; FAQ answer
start < 2.5 / 4 s → **missed**: even an instant answer waits for the filler to finish (~3.5 s), and the p95 tail
comes from turns where Sara spoke two waiting lines. Real-brain answers: 4.6–6.2 s for the brain alone.

Language match (judge, val + test): Darija 16/20, French 9/9, English 1/3. **This varies a lot from run to run**
with the same model: the val + test run before the greeting fix had Darija 4/20, and train 11/19 then 10/19.

## The judges (D6) and labels
- Language match agrees with 40 labels at 98% (Darija 95%, every language ≥ 80%): trusted. The facts
  extraction was right on 8 of 9 labeled relays (once it kept a waiting phrase as a "fact").
  Labels: `evals/datasets/live_judge_labels.jsonl`; report: `evals/reports/live_judge_agreement.md`.
- **The labels were written by Claude, at your request, not by a native Darija speaker.** A native check of
  the Darija items is still worth doing before Phase 9 optimizes against this judge.

## What the failures are (details in `docs/failures/`)
1. **Language drift** (the biggest loss): Darija and English customers often get French replies. Not caused by
   the greeting (tested). Open for Phase 9 (`optimize_anything` on the instruction against the language metric)
   and Phase 8 (spoken Darija is a stronger signal than typed Latin-script Darija).
2. **Identity confirmed before the caller answered** (seen on both 4 and 3.8): now blocked in code; the metric
   still blames Sara. **Identity confirmation skipped** when the "yes" comes with a question (simulator): the
   call loops, open for Phase 9.
3. **The brain asks questions without `next_action: ask_customer`** and without a proposal: in the return
   persona the return was never prepared; Sara then tried `confirm_action` with an invented id (code refused).
   Open (Phase 4 item, Phase 9).
4. **Placeholder tool arguments**: `verify_customer(phone="unknown")` before the caller says a number. Harmless
   (code answers `invalid_phone`), open for Phase 9.
5. **Latency**: the filler always plays in full, and a stale `still_working` update can delay the answer.
   Phase 8.4.

Known metric limit: in `sim-darija-return` the live transcription of Sara's own speech came back garbled
("2026-1্ডুওলিট2-13"), and the number check read a "1" from it (`ungrounded_number`). It is a transcription
artifact, not a claim; left as is (rare), noted here.

## What was not checked
- Audio: everything here is typed text (L2). Digit capture from speech, barge-in, the filler being cut off,
  the 2 s wait of the confirm guard on real transcriptions, and Darija speech: Phase 8 (L3).
- One run per configuration: no confidence intervals; the language numbers above show how noisy one run is.
- `gemini-2.5-flash-native-audio` was not tuned (default thinking), see decision 0005.

## Cost of Phase 5
Gemini Live: free tier, $0. OpenAI: about **$0.37**: $0.36 measured (judges on every L2 run, simulator,
the real brain in simulated calls), plus an estimated ~$0.01 for the stopped first selection runs and the two
real-backend calls. Query embeddings in the simulator are not counted (fractions of a cent).
