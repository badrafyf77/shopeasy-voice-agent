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

Open **Manager → Call monitoring** for coverage, threshold alerts and product outcomes. The background
worker scores completed real calls and saves results in their traces. On deployments with the Modal
endpoints configured, set `SHOPEASY_MONITORING_JUDGES=true` to enable after-call judging. DeepSeek
V4.1 Flash scores session success. Kimi K3.1 Pro scores unsupported replies and contradictions. The
worker groups outstanding calls and sends requests asynchronously through the configured Modal chat
endpoints. With the backend stopped, backfill once with:

```bash
uv run python -m shopeasy.evals.monitoring --judges
uv run python -m shopeasy.evals.weekly_monitoring --days 7
```

The daily queue refreshes at 09:00 Casablanca time while the backend runs. The Review calls tab shows the
queue notice. Safety alerts use the security log as calls happen. Review all calls at low volume. At higher
volume the queue targets 50% failures, 30% uncertain cases and 20% random cases, with safety calls included
separately. Reviewers can label guardrail trips on passing calls so the dashboard can measure false
positives against the 1% target. The report displays the sample size and pending reviews.

Once a week, read the local report at `data/reviews/monitoring-<date>.html` alongside the queue. Compare
language and length slices before interpreting a pattern. Review at least 20 calls for a candidate pattern
and confirm a testable rule covering 70–80% of them. Record a confirmed failure in the failure log, then
define or update its rubric, add 5–10 reviewed golden cases, and add or update its evaluator. Measure
one fix at a time and run the deploy gate before shipping. Watch the corresponding rate afterward.

Every three weeks, review fresh examples and use **Add to judge split** to assign reviewed calls to train,
dev or test. The weekly report compares the current model with human labels on the fresh test assignments.
Keep train examples for prompt work and dev examples for tuning. After a judge model or prompt change,
run `uv run python -m shopeasy.evals.monitoring --calibrate` against the frozen held-out split. A corrected
rate and threshold alerts require a matching model and prompt with both TPR and TNR above 90%. Relabel the
anchor set and audit the golden set monthly.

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

Any change to the Live model, Sara's instruction or tools, the brain, a judge, or `config/limits.yaml` ships
only after the deploy gate (Phase 16, method in `evals/golden/README.md`):

```bash
uv run python -m shopeasy.evals.deploy_gate
```

Paid (~$0.30: brain, simulated callers, judges through the Batch API; Live on the free tier); give the cost
estimate first. It fails when a golden case fails (a safety case must pass all 3 runs) or when a failure mode's
rate, at the high end of its range, is above its threshold (`evals/golden/thresholds.yaml`). The report is
`evals/reports/deploy-*/report.md`. A pass means "we broke nothing we know about", not "quality is good".

GitHub CI runs the free checks on every commit: ruff, pytest and the leakage check (no golden caller line in
Sara's instruction, the brain's prompts or a judge's examples).

## 5. Models: pinned ids and upgrades

The ids in use (settings, `.env.example`; judges in `evals/judges/models.json`):

| Role | Model | In use since |
|---|---|---|
| Sara (Live) | `gemini-4-live`, fallback `gemini-3.8-live` | 2026-12 (decision 0005) |
| Brain | `openai/gpt-6-luna`, reasoning low; fallback `gemini/gemini-3.8-flash` | 2026-12 (decision 0007) |
| Judges | `openai/gpt-6.1-terra`; `contradicts_itself` on `modal/moonshotai/Kimi-K3.1-Pro` | 2026-12-10 |
| Customer simulator | `openai/gpt-6.1-terra` | 2026-12 |

- **Pinned.** A model id changes only in a commit, and that commit goes through the deploy gate. Where a provider
  serves dated snapshots, pin the dated id. Each trace header records the versions that answered, and each judge
  run records the model the provider says it served (`served`).
- **Maximum age: 12 months** (Claude's draft, yours to change). Older than that, plan an upgrade: providers retire
  models and old ones fall behind.
- **Upgrade routine** (ch9): change the id → run the deploy gate → try removing workaround instructions written
  for the old model (specification fixes stay) and run the gate again → read 10 new calls or replays and look for
  new failure modes (Phase 13's method) → only then ship. A judge's model change also needs its TPR/TNR measured
  again on test (`measure judge MODE --split test`).
- **"Nothing changed on our side?"** If rates move with no commit: run the gate again on the same commit, compare
  the `served` model ids and the trace versions with the last gate's, and check the provider's status page. A
  different served id, or the same id with different numbers, points at the provider: note it in the failure log.
