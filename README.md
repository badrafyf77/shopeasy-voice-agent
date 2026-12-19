# ShopEasy voice support agent

Sara is a voice agent that handles customer support calls for ShopEasy, a fictional Moroccan marketplace. She speaks
Darija, French and English, follows callers who mix them, and works in the browser.

She can track an order, cancel it, prepare a return, explain a refund, answer policy questions, search the catalog,
and open a ticket for a person to call back. Every refund waits for a manager's approval.

**Last deploy gate: passed** (2026-12-19). 25 of 25 golden cases and 10 of 10 end-to-end conversations, with no
safety failure. [Results and limits](docs/evaluation.md)

## How it works

```mermaid
flowchart TD
    B["Browser (Next.js)<br/>call page · manager desk"]
    L["Sara, the voice<br/>Gemini Live on Google ADK"]
    C["Code layer (FastAPI)<br/>identity · consent · output gate · trace"]
    S["Brain: supervisor<br/>LangGraph + DSPy"]
    P["Specialists<br/>orders · returns and refunds · FAQ · catalog"]
    R["MCP server<br/>read only"]
    W["MCP server<br/>proposals and writes"]
    D[("SQLite shop")]
    M["Manager<br/>approves refunds"]

    B <-->|audio and events over WebSocket| L
    L -->|tool calls| C
    C -->|request in English| S
    S --> P
    P --> R
    P -->|propose only| W
    C -->|after the caller's yes| W
    R --> D
    W --> D
    M -->|decision| C
```

1. **Sara talks, the brain thinks.** Sara holds the conversation but never answers a shop question from memory. She
   sends it to the brain, which routes it to up to three specialists in parallel.
2. **Specialists propose, code executes.** They can read the shop and prepare an action. Code runs it only after the
   verified caller says yes, with a one-off token for that order.
3. **Every answer is checked.** The output gate masks personal data and cleans the text before Sara sees it.
4. **Every call is one trace.** Transcript, tool calls, brain steps and timings go to one masked log, read by the
   manager desk and by the evaluation tools.

More detail: [architecture](docs/ARCHITECTURE.md) · [security and privacy](docs/security.md) ·
[decision records](docs/decisions/README.md)

## Stack

| Part | Technology |
|---|---|
| Voice | Gemini Live, Google ADK |
| Agent brain | LangGraph, DSPy, native tool calling; model set by configuration (OpenAI, or DeepSeek on Modal) |
| Tools | Two MCP servers with per-call JWTs |
| Search | LightRAG on the help center, embeddings for the FAQ and catalog |
| Backend | Python 3.12, FastAPI, SQLite, Presidio for masking personal data |
| Frontend | Next.js, TypeScript, Tailwind, shadcn/ui |
| Operations | Docker Compose, MLflow, GitHub Actions |

## Quick start

You need [uv](https://docs.astral.sh/uv/), Docker, a Google API key and an OpenAI API key.

1. Copy the settings file, then fill in `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `SHOPEASY_JWT_SECRET` (at least 32 bytes)
   and `SHOPEASY_ADMIN_TOKEN`:

   ```bash
   cp .env.example .env.local
   ```

2. Start everything. The shop database is created on the first run:

   ```bash
   docker compose up --build
   ```

3. Open http://127.0.0.1:8080/call, pick a demo customer and start the call. The customer's phone number is on the
   page: Sara asks for it.

| Page | Address |
|---|---|
| Call Sara | http://127.0.0.1:8080/call |
| Manager desk (admin token) | http://127.0.0.1:8080/manager |
| MLflow | http://127.0.0.1:5000 |

Calls use your API keys and are recorded to a local volume. Set `SHOPEASY_RECORD_CALLS=false` to turn recording off.

### Help-center search

Long help-center answers need an index, which is not in git. Building it costs about $0.10. Without it, Sara still
answers from the FAQ.

```bash
uv run python -m shopeasy.shop.docs_rag --build
```

## Development without Docker

Install the packages and create the shop (30 customers, 99 products, about 135 orders):

```bash
uv sync
```

```bash
uv run python -m shopeasy.shop.seed
```

Then run each of these in its own terminal:

```bash
uv run uvicorn --factory shopeasy.mcp_servers.readonly.server:create_app --port 8001
```

```bash
uv run uvicorn --factory shopeasy.mcp_servers.readwrite.server:create_app --port 8002
```

```bash
uv run uvicorn shopeasy.api.app:app --port 8000
```

```bash
cd frontend && npm ci && npm run dev
```

To try the brain in text, on a copy of the shop, add `--real` for the paid model or leave it out for a free stand-in:

```bash
uv run python -m shopeasy.brain.cli --customer C003
```

## Tests and evaluation

These checks are free and run in CI:

```bash
uv run ruff check . && uv run ruff format --check . && uv run pytest -q
```

```bash
cd frontend && npm run lint && npm run build && npm run test:e2e
```

Changes to Sara, the brain, the tools or the limits must also pass the deploy gate. It calls paid model providers and
needs the Modal settings in `.env.example`:

```bash
uv run python -m shopeasy.evals.deploy_gate --modal
```

The gate runs 25 golden cases three times each and ten full conversations, then checks them for unsafe actions,
contradictions and unsupported facts. See [evaluation](docs/evaluation.md) for the test levels, datasets and results.

## Project layout

| Path | Content |
|---|---|
| `backend/shopeasy/live/` | Sara: instructions, tools and the live call |
| `backend/shopeasy/brain/` | Supervisor, specialists, refund reviewer |
| `backend/shopeasy/core/` | Identity, consent, limits, output gate, refund workflow |
| `backend/shopeasy/mcp_servers/` | The read-only and read-write MCP servers |
| `backend/shopeasy/shop/` | Shop data, business rules, search |
| `backend/shopeasy/api/` | WebSocket and REST endpoints |
| `backend/shopeasy/observability/` | Call traces, security log, MLflow |
| `backend/shopeasy/evals/` | Runners, metrics, judges, deploy gate, monitoring |
| `backend/tests/` | Test suite |
| `frontend/` | Call page, manager desk, recording page |
| `evals/` | Datasets, golden cases, rubrics, labels |
| `config/limits.yaml` | Time limits, retries, guardrail values |
| `docs/` | Documentation, and the help-center articles Sara searches (`docs/shop-docs/`) |

## Documentation

| Document | Read it to |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | understand the design and the business rules |
| [Evaluation](docs/evaluation.md) | see how quality is measured and the last results |
| [Security](docs/security.md) | see the guardrails, privacy rules and accepted risks |
| [Runbook](docs/runbook.md) | debug a call, review real calls, ship a change |
| [Decision records](docs/decisions/README.md) | learn why a choice was made |
| [Failure log](docs/failure-log.md) | see past failures and what they became |

## Limits

This is a local demo with fictional customers and payments. It has no real login for callers and no cloud deployment.
Shop answers take about 5 seconds, above the 3.5-second target. Use only made-up customer data.
