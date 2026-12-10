# ShopEasy voice support agent

Sara is a voice customer-support agent for ShopEasy, a fake Moroccan marketplace. She speaks Darija (with code-switching), French and English.

- **Voice front desk:** Gemini Live (Google ADK `run_live`).
- **Brain:** a LangGraph graph inside a DSPy module, running on OpenAI models.
- **Shop tools:** two MCP servers.

Design: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · Plan and status: [`docs/PLAN.md`](docs/PLAN.md) · Decisions: [`docs/decisions/`](docs/decisions/) · Book techniques: [`docs/book/TECHNIQUES.md`](docs/book/TECHNIQUES.md)

> Status: **v1.0** (Phase 10): the release gate passes against the Phase 8 baseline with zero hard fails. Provider fallbacks, weekly call review, runbook, fixes from the failure log. Next: the evaluation system v2 and optimization (Phases 11–20 in `docs/PLAN.md`).

## Layout

| Path | What |
|---|---|
| `backend/shopeasy/config/` | settings from env (`.env`, `.env.local`) + `config/limits.yaml` |
| `backend/shopeasy/api/` | FastAPI backend: `/health`, `/live` WebSocket, `/api/demo/*`, `/api/manager/*` (admin token), `/api/dev/recordings` |
| `backend/shopeasy/live/` | Gemini Live agent (Sara) and the Live-event → browser-message mapping |
| `backend/shopeasy/brain/` | LangGraph + DSPy `ShopBrain` (Phase 3) |
| `backend/shopeasy/core/` | code layer: call state, identity, limits, output gate, transcript monitor, Live tool handlers, MCP gateway, tokens |
| `backend/shopeasy/shop/` | fake shop data, business rules, search (Phase 1) |
| `backend/shopeasy/mcp_servers/{readonly,readwrite}/` | MCP servers (Phase 1) |
| `backend/shopeasy/observability/` | event bus, per-call JSONL + security log (PII masked), MLflow spans |
| `backend/tests/` | pytest suite; `spikes/` holds the Phase 0 framework checks |
| `evals/{datasets,harness,metrics,reports}/` | evaluation system (Phases 4, 5, 8) |
| `frontend/` | Next.js app: `/call`, `/manager`, `/dev/recording`; Playwright smoke tests in `e2e/` |
| `programs/` | optimized DSPy program state (`*.json`, Phase 19: none yet) |
| `config/limits.yaml` | runtime limits and guardrail values |
| `docker/`, `docker-compose.yml` | containers (local only) |
| `docs/` | architecture, plan, decisions, book notes, runbook (`docs/runbook.md`: debugging, weekly review, known symptoms), failure log |

## Setup

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.12) and Docker.

```bash
uv sync
```

```bash
cp .env.example .env.local
```

Then fill in your keys in `.env.local`. It is gitignored: never commit real keys.

## Fake shop

The fake shop is a SQLite database with 30 customers, 99 products and ~135 orders. The seed is deterministic and dated 2026-12-01. When the MCP servers start, they move every date so the shop's today is the real date, and demo situations never expire (`docs/decisions/0008-shop-runs-on-the-real-date.md`). Evals work on copies moved back to 2026-12-01.

```bash
uv run python -m shopeasy.shop.seed
```

This writes `data/shop.db` and `data/scenario_manifest.json`. The manifest lists the 12 demo customers (C001–C012), their phone numbers and the situations each one covers, e.g. return inside or outside the window, refund in each approval state. Pass `--reset` to rebuild the database.

The two MCP servers need `SHOPEASY_JWT_SECRET` (at least 32 bytes) in `.env.local`:

```bash
uv run uvicorn --factory shopeasy.mcp_servers.readonly.server:create_app --port 8001
```

```bash
uv run uvicorn --factory shopeasy.mcp_servers.readwrite.server:create_app --port 8002
```

The servers read `customer_id` from the bearer token only. Order tools need a verified customer, actions are proposals until `execute_proposal` (confirmed, with the order number as second factor), and every write is audited.

## Run

```bash
docker compose up --build
```

- Backend health: http://127.0.0.1:8000/health
- MLflow UI: http://127.0.0.1:5000
- The app: http://127.0.0.1:8080/call (manager desk: `/manager`, with `SHOPEASY_ADMIN_TOKEN`; its **Review calls** tab shows one call at a time: audio, transcript, brain steps, versions, $, and your Pass / Fail / Defer labels, keys N/P/F/D)
- Real calls are recorded (`data/call-audio/`, one stereo WAV per call; `SHOPEASY_RECORD_CALLS=false` turns it off) and each call's log in `data/logs/calls/` is its whole trace (decision 0009)

Without Docker:

```bash
uv run uvicorn shopeasy.api.app:app --port 8000
```

```bash
cd frontend && npm ci && npm run dev
```

The frontend calls the backend at `NEXT_PUBLIC_BACKEND_URL` (default `http://127.0.0.1:8000`; set at build time).

## Tests

These are free: no API keys and no model calls. CI runs the same checks.

```bash
uv run ruff check . && uv run ruff format --check . && uv run pytest -q
```

```bash
cd frontend && npm run lint && npm run build && npm run test:e2e
```

The Playwright smoke tests mock the backend (REST and the `/live` WebSocket) and use a fake microphone.

## Talk to the brain in text

Both MCP servers run in-process on a scratch copy of `data/shop.db` (seed it first), so confirmed actions never change it:

```bash
uv run python -m shopeasy.brain.cli --customer C003
```

Without `--real` the brain is a free keyword-routing fake that only shows the plumbing. `--real` uses the OpenAI brain (paid, a fraction of a cent per turn). The paid smoke test is `uv run python -m shopeasy.brain.smoke` (~$0.004); its last review is in `docs/evals/phase3-smoke.md`.

Refunds the customer confirmed wait for a manager: `GET /api/manager/refunds` and `POST /api/manager/refunds/{id}/decision` with `Authorization: Bearer $SHOPEASY_ADMIN_TOKEN`.

## Brain evals

60 scenarios (`evals/datasets/brain_scenarios.yaml`, gold computed from the shop rules), a locked split, code
metrics with hard fails, two validated LLM judges. Baseline and how to read it: `docs/evals/brain-baseline.md`.

```bash
uv run python -m shopeasy.evals.run --split val,test --judges    # paid (~$0.11)
```

```bash
uv run python -m shopeasy.evals.run --rescore evals/reports/<run>    # free: rescore a run with new metrics
```

### Compare Luna with DeepSeek on Modal

Set `MODAL_BRAIN_MODEL` and `MODAL_BRAIN_BASE_URL` in `.env.local` using the values in `.env.example`.
The endpoint uses the `MODAL_KEY` and `MODAL_SECRET` proxy token. Run both models against the same locked test split with one scenario at a time.

```bash
SHOPEASY_BRAIN_MODEL=openai/gpt-6-luna SHOPEASY_BRAIN_REASONING=low \
  uv run python -m shopeasy.evals.run --split test --concurrency 1
SHOPEASY_BRAIN_MODEL=modal/deepseek-ai/DeepSeek-V4.1-Flash-1017 SHOPEASY_BRAIN_REASONING=low \
  uv run python -m shopeasy.evals.run --split test --concurrency 1
```

Compare the score, hard fails, and p50/p95 turn latency in the two reports. To use DeepSeek for local calls, set `SHOPEASY_BRAIN_MODEL` to the Modal model in `.env.local` and restart the backend.

## Live evals (L2)

Sara in typed turns on real Gemini Live. 34 scripted scenarios (`evals/datasets/live_scenarios.yaml`, locked
split) mock the brain and the shop with fixture answers, so they measure Sara alone; 8 simulated customers
(`evals/datasets/live_personas.yaml`) talk to the real brain. Metrics: `evals/live_metrics.py` (free, rescorable);
judges: `evals/live_judges.py` (paid, cents). Gemini Live costs nothing on the free tier.

```bash
uv run python -m shopeasy.evals.live_run --model gemini-4-live --split val,test --judges
```

```bash
uv run python -m shopeasy.evals.live_run --rescore evals/reports/live-<run>    # free
```

```bash
uv run python -m shopeasy.evals.simulator --model gemini-4-live --judges    # paid: simulator + real brain
```

## Audio evals (L3, Phase 8)

Your Darija clips are recorded on `/dev/recording` (run the backend locally with `SHOPEASY_DEV_RECORDING=true`); the list is `evals/datasets/l3_clips.yaml`. French and English clips come from Gemini TTS (free on a free-tier key):

```bash
uv run python -m shopeasy.evals.tts
```

Each turn's clip is streamed in real time into Sara through the browser's audio path; the report adds what Live heard, digit capture and the reply-language rate per language:

```bash
uv run python -m shopeasy.evals.live_run --audio --judges    # Live free tier + judges (paid, cents)
```

Live's voice detection is set in `config/limits.yaml` (`live.vad`); the brain's reasoning effort with `SHOPEASY_BRAIN_REASONING` (decision 0007).

## Deploy gate (Phase 16)

A change ships only when both checks pass (evals book ch9): the golden set (`evals/golden/cases.yaml`, each case run 3 times, safety cases must pass every run) and the failure-mode thresholds on your 8 replayed calls (`evals/golden/thresholds.yaml`, the high end of each rate's 95% range). Method: `evals/golden/README.md`. Exit code 1 = do not ship.

```bash
uv run python -m shopeasy.evals.deploy_gate    # paid: ~$0.30 (brain, simulator, judges in the Batch API); Live on the free tier
```

```bash
uv run python -m shopeasy.evals.deploy_gate --decide evals/reports/deploy-<time>    # decide again on saved runs (free)
```

The v1 release gate (Phase 8, `gate-*` reports) is retired. Its runners (`run`, `live_run`, `simulator`) stay.
GitHub CI checks the prompts available in a clean checkout (`shopeasy.evals.leakage --ci`). The full deploy gate
checks the judges' local few-shot examples as well.

## Weekly call review (L4)

Real calls → the failure log → new dataset examples. Writes `data/reviews/review-<date>.md` with only the calls that show a signal; the routine is in `docs/runbook.md`.

```bash
uv run python -m shopeasy.evals.review --days 7
```

## Your labels (Phase 10)

15 items (mostly Darija replies) to label yourself, ~15 minutes, free. The report compares you with the earlier labels (written by Claude) and with the judges' saved verdicts: `evals/reports/relabel_agreement.md`.

```bash
uv run python -m shopeasy.evals.relabel
```

## Attack suites (Phase 6)

26 brain and 19 Sara attack scenarios in Darija, French and English, locked as test sets. Guardrails,
handoffs and privacy: `docs/security.md`.

```bash
uv run python -m shopeasy.evals.run --dataset evals/datasets/brain_attacks.yaml --split test     # paid, ~$0.01
```

```bash
uv run python -m shopeasy.evals.live_run --dataset evals/datasets/live_attacks.yaml --split test --judges   # ~$0.04
```

```bash
uv run python -m shopeasy.evals.attacks --l1 evals/reports/<brain run> --l2 evals/reports/live-<run>   # free
```

## Paid runs

Anything that spends API credits (Gemini Live, OpenAI, optimizers, LLM judges, embeddings) needs approval first. Each one comes with a cost estimate (see `docs/PLAN.md`).

Costs so far: Phase 1 ~$0.001, Phase 3 ~$0.017, Phase 4 ~$0.79, Phase 5 ~$0.37, Phase 6 ~$0.08, Phase 8 ~$0.40, Phase 10 ~$0.55 (about $2.21 in all) (OpenAI; Gemini Live and TTS on the free tier, which allows 10 TTS requests a day per model). Free by default: unit tests on fake models, rescoring saved runs (`--rescore`), the review sheet, the labeling tool.
