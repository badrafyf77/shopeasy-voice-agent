# Runbook

How to debug a bad call, review real calls every week, and ship a change. Book ch10 (H8 debug order) and
ch11 (failures become examples).

## 1. A call went wrong: the debug order (book ch10)

1. **Read the trace.** Everything one call did is in `data/logs/calls/<call_id>.jsonl` (Docker: the
   `backend-data` volume, `/data/logs`): the masked transcript, every tool call with its status and time, the
   brain's steps, the guardrail flags, handoffs, fallbacks. The brain's own trace (supervisor, specialists, the
   full prompt and raw model output) is in MLflow (`MLFLOW_TRACKING_URI`, experiment `shopeasy-calls`).
   Guardrail events are also in `security.jsonl`.
2. **Reproduce it.** The brain in text, with the `request_en` from the `ask_brain` tool call:
   `uv run python -m shopeasy.brain.cli --customer C003 --real` (paid, a fraction of a cent). DSPy's dev cache
   returns the same answer for the same input; change the wording slightly for a fresh sample. Sara's side:
   write the turns as an L2 scenario and run `live_run --ids <id>` (Live free tier), or the clip as L3.
3. **Find the stage.** Walk the call in order and stop at the first wrong output:
   what Live heard (`input_transcript`) → Sara's tool call (`ask_brain` request, phone digits) → the supervisor's
   tool calls → the specialist's MCP calls and results → the merged `BrainAnswer` → the output gate flags →
   what Sara said (`output_transcript`).
4. **Check the regime.** Model and fallback (`SHOPEASY_*_MODEL`; a `fallback` brain step or a `live_fallback`
   event means the other provider answered), reasoning effort (decision 0007), adapter and native tool calls
   (decision 0002), data (`data/shop.db` reseeded?), config (`config/limits.yaml`: VAD, timeouts, limits),
   ADK version (decision 0004).
5. **Turn it into an example, never a prompt rule** (book ch4). Add its row to `docs/failures/README.md`
   (input, what you wanted, what went wrong, the corrected answer) and the scenario to a train/val dataset
   (never the locked test). Code bugs get a test.

## 2. Weekly review of real calls (L4)

```bash
uv run python -m shopeasy.evals.review --days 7
```

It writes `data/reviews/review-<date>.md` (gitignored: it holds masked transcripts) with only the calls that
show a signal: guardrail flags, a confirm tried before the customer answered (`wait_for_answer`), technical
problems, timeouts, an offer of a person, handoffs, injections, provider fallbacks. For each call: its
transcript, a failure-log row to fill, and a scenario stub with the customer's turns. Keep the real failures
(step 5 above), note the others in one line, then run the evals again. About 15 minutes a week.

## 3. Known symptoms

| Symptom | Likely cause | What to do |
|---|---|---|
| Sara greets, then never reacts to speech | no `input_transcript` events: audio not reaching Live, mic blocked | check the browser's mic permission; `live/agent.py` sends audio as `audio=` (failure log 2026-12-06) |
| A short "yes" / "Ah." is ignored | voice detection missed it | `live.vad.start_sensitivity: high` (Phase 8) |
| The caller is cut off while saying a number | end-of-speech too eager | keep `live.vad.end_sensitivity` at the default |
| Darija caller answered in French | known language drift | Phase 19; log the call as an example |
| "Live session failed" in the browser | the Live model is down or over quota | a failure before the call starts switches to `gemini-3.8-live` automatically; otherwise check the key's quota (free tier) |
| A `fallback` brain step | OpenAI outage | `FallbackBrain` answered with Gemini; if both fail, Sara apologizes and offers a person after 2 failures |
| Answers are slow | the brain's 3–5 sequential calls | latency stages in the L3 report (`docs/evals/l3-audio.md`) |
| A `template_leak` flag | the Live model spoke its chat template | log it; frequent = consider the fallback model |
| `docs_unavailable` from `search_docs` | the help-center docs index is not built on this machine (`data/` is not in git) | `uv run python -m shopeasy.shop.docs_rag --build` (~$0.10, ~10 min); rebuild after editing `docs/shop-docs/` (decision 0012) |
| A brain answer about warranty, installation, security… is wrong | the docs or the retrieval | `search_docs` results are in the trace (`Retrieve` steps); check the section, then `evals/datasets/docs_scenarios.yaml` |

## 4. Shipping a change

Any change to the Live model, Sara's instruction or tools, the brain, or `config/limits.yaml` ships only after
the release gate:

```bash
uv run python -m shopeasy.evals.gate
```

Paid (~$0.10 OpenAI; Live on the free tier); ask before running it. It fails on a failed test, a run error, a
hard fail, or a language score below the last gate, and lists every item that scored lower for your review
(`evals/reports/gate-*/report.md`).
