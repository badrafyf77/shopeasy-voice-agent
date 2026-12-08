# Audio (L3) evals and latency: Sara on `gemini-4-live`

Plan tasks 8.1–8.5, 2026-12-06. Book D12 (evaluate the finished product in the user's form) and D13 (latency as a
first-class metric).

## What was measured
- **Clips** (`evals/datasets/l3_clips.yaml`): the L2 scenarios spoken, one clip per customer turn, so the gold
  answers are reused. 36 Darija clips recorded by you (5 with background noise; phone numbers said digit by digit,
  in pairs and mixed), 16 French/English clips from Gemini TTS (free tier; `gemini-3.8-flash-lite-tts` and
  `gemini-3.1-flash-tts-preview`, four voices). 21 scenarios, 52 customer turns + 21 greetings.
- **Harness** (`live_run --audio`): each clip streams in real time (100 ms chunks) through the same audio path as
  the browser, with silence between turns; the code layer is real, the brain and shop are fixtures. The turn's
  t0 is the end of your speech in the clip (not the end of the file). Two turns are spoken over Sara (barge-in).
  `--brain-delay 4.3` holds the fixture brain's answer for the real brain's L1 median, for end-to-end timing.
- **Metrics added**: `digits` (every phone or order number the caller said reaches a tool unchanged), reply
  language rate per language (validated judge), barge-in stop time, latency stages, `unsaid_order_number`.

## Runs (OpenAI judges ≈ $0.035 each, Live on the free tier)

| Run | Settings | Score | Hard fails | Darija lang. | Darija digits | Barge-in stopped | First audio p50 / p95 | Orders answer p50 / p95 |
|---|---|---|---|---|---|---|---|---|
| `l3-20261206-142916` | Darija only, default VAD | 0.92 | 0 | 0.82 | 0.80¹ | 1 / 1 | 1.55 / 1.93² | 5.13 / 6.28³ |
| `l3-20261206-144427` | default VAD, update at 3 s | 0.90 | 1 | 0.79 | 0.93 | 2 / 2 | 1.89 / 2.83 | 6.14 / 10.68³ |
| `l3-20261206-145434` | VAD start+end high, brain 4.3 s | 0.86 | 1 | 0.89 | **0.67** | 1 / 2 | 1.81 / 4.29 | 10.00 / 16.94 |
| **`l3-20261206-150504`** | **VAD start high, update at 5 s, brain 4.3 s** | **0.96** | **0** | 1.00 | 0.93 | 2 / 2 | 1.89 / 3.08 | **6.46** / 13.09 |

¹ before the metric fix for numbers glued to letters. ² measured from the end of the file (≈0.7 s too low).
³ instant fixture brain.

French: language 0.88–1.00, digits 0.5 (n = 4). English: language 0.83–0.86, digits 1.0 (n = 2). One run per
setting, and the L1 brain varies by ±0.03 between identical runs, so small differences are noise; the large
ones (digits 0.93 → 0.67, orders answer 10.0 → 6.5 s) are not.

## What we changed (config/limits.yaml)
- **Voice detection: start sensitivity high.** With Gemini's default, a short "Ah." (0.3 s of speech) was missed
  in 2 of 2 runs and the call stalled; with high start sensitivity it was heard. **End sensitivity stays at the
  default**: high end sensitivity cut callers off at the pauses between digit groups (Darija digits 0.93 → 0.67).
- **"Still working" update at 5 s instead of 3 s.** With a realistic brain (4.3 s), the 3 s update made Sara
  speak a second waiting line and the answer waited behind it (orders p50 10.0 s → 6.5 s). With the filler
  ending about 3 s after the tool call, the silence before a 5 s update stays under 2 s.
- **Brain reasoning effort low** (decision 0007): L1 p50 5.4/4.7 s → 4.3 s at equal quality.

## Latency against the targets (ARCHITECTURE §3), final settings

| Stage | p50 | p95 | Target p50 / p95 | |
|---|---|---|---|---|
| End of speech → Sara speaks (turns without ask_brain) | 1.89 | 3.08 | 0.8 / 1.5 | ✗ |
| End of speech → ask_brain called | 1.31 | 7.97 | | |
| ask_brain called → waiting line | 0.72 | 1.06 | 1.0 / 2.0 | ✓ |
| Brain (L1, real) | 4.3 | 9.4 | | |
| Result → Sara speaks it | 0.70 | 2.24 | | |
| End of speech → answer starts, orders | 6.46 | 13.09 | 3.5 / 6.0 | ✗ |
| End of speech → answer starts, FAQ | 7.24 | 7.24 | 2.5 / 4.0 | ✗ (n = 2) |
| Barge-in: caller starts → Sara stops | 0.22, 0.98 | | | |

**Gaps (not met in Phase 8):**
1. **The brain** (4.3 s p50, 9.4 s p95) is two thirds of an answer: 3–5 sequential LLM calls at ~1–1.5 s each.
   The 3.5 s orders target needs about one call. Phase 9: optimize for fewer calls (the supervisor answering
   simple lookups itself, fewer ReAct turns), and compare faster models (9.4/9.5).
2. **Live's own reaction** (end of speech → first audio 1.9 s p50) includes Gemini's end-of-speech wait; the
   only setting that shortens it (end sensitivity high) breaks digit capture. Open: a shorter `silence_ms` test,
   and whether `gemini-3.8-live` reacts faster (decision 0005 measured typed turns only).
3. **p95 tails** (13 s): an ask_brain call that comes late (Live waits for more words, 8 s p95) plus the update
   line. Longest silence (target < 3 s) is not measured yet.

## Other findings (all in `docs/failures/README.md`)
- **Language on real voice**: Darija replies in Darija 0.79–1.00 across runs; slips into French or formal Arabic
  ("تم إلغاء الطلب بنجاح"), and an English injection was refused in French. Phase 9.6 targets this.
- **Order numbers lose zeros** in speech recognition ("SE-100003" → "SE-10003"), in French and Darija; phone
  numbers came through. Supports decision 0006 (orders by description).
- **Chat template leak**: once, Sara spoke ">assistant I'm thrilled to be part of the team…". New monitor flag.
- **Barge-in on a yes/no question**: interrupted with "no, keep it", Sara twice sent the answer to the shop instead
  of declining the action (turn timed out). Open: Phase 9 example.
- **Identity read-back and confirm in one turn** (1 run): the code guard answered `wait_for_answer`; nothing was
  confirmed. Known pattern, Phase 9 example.

## First release gate (8.6): `evals/reports/gate-20261206-153524`
L0 pytest ✓ · L1 brain locked test: Darija 0.99, French 0.98, English 0.72 (3 items) · L2 Sara locked test
(two runs averaged): Darija 0.87, French 0.98, English 0.89 · L3: Darija 0.94, English 0.98, French 0.79.
**FAILED** on one L3 hard fail (`order-fr-01#1`, `identity_skipped`: the name read back and `confirm_identity`
called in the same turn; the code guard answered `wait_for_answer`, nothing was confirmed). It is the first
gate, so it is the baseline Phase 9 is compared with; Phase 9 must clear this hard fail for the gate to pass.
Two identical L2 runs gave Darija 0.77 and 0.98 (a whole call drifting to French), so the gate runs L2 twice.
OpenAI cost of the gate: $0.075.
