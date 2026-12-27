# ShopEasy voice support agent

Sara is a voice agent that handles customer support calls for ShopEasy, a fictional Moroccan marketplace. She speaks
Darija, French and English, follows callers who mix them, and works in the browser.

She can track an order, cancel it, prepare a return, explain a refund, answer policy questions, search the catalog,
and open a ticket for a person to call back. Every refund waits for a manager's approval.

**Last deploy gate: passed twice in a row** (2026-12-26). 25 of 25 golden cases both times, 10 and 9 of 10 end-to-end
conversations, and no safety failure. [Results and limits](docs/evaluation.md)

## How it works

```mermaid
flowchart TD
    U["👤 <b>Caller</b><br/>Darija, French, English"]
    S["🎙️ <b>Sara, the voice</b><br/>checks who is calling<br/>asks the brain<br/>confirms actions<br/>arranges a callback"]
    B["🧠 <b>Brain</b><br/>orders<br/>returns and refunds<br/>shop policies<br/>product search"]
    D[("🗄️ <b>Shop data</b>")]

    U -->|asks a question| S
    S -->|passes it on| B
    B -->|looks it up| D
    D -->|facts| B
    B -->|checked answer| S
    S -->|replies by voice| U
```

**Example: "I want to cancel my order."**

1. **Sara** asks for the phone number and confirms the caller's name.
2. She passes the request to the **brain**, which finds the order and prepares the cancellation.
3. Sara asks, "Shall I cancel it?" Nothing happens until the caller says yes.
4. After the yes, the order is cancelled. If money is due back, a **manager** approves the refund.

| Part | What it does | Tools |
|---|---|---|
| **Sara** (Gemini Live) | Talks to the caller and passes shop questions to the brain | `verify_customer`, `confirm_identity`, `ask_brain`, `confirm_action`, `transfer_to_human`, `callback_status`, `report_security_attempt` |
| **Brain** (LangGraph + DSPy) | Picks the right specialist: orders, returns and refunds, policies, products | Shop lookups and prepared actions, through two MCP servers |
| **Safety code** (FastAPI) | Runs an action only after a yes, hides personal data, records each call | None: it checks every step above |

More detail: [architecture](docs/ARCHITECTURE.md) · [security and privacy](docs/security.md) ·
[decisions](docs/decisions.md)

## Stack

| Part | Technology |
|---|---|
| Voice | Gemini Live, Google ADK |
| Agent brain | LangGraph, DSPy, native tool calling; DeepSeek on Modal by default (model set by configuration) |
| Tools | Two MCP servers with per-call JWTs |
| Search | Vector search over the help center, FAQ and catalog, called by the agents as a tool |
| Backend | Python 3.12, FastAPI, SQLite, Presidio for masking personal data |
| Frontend | Next.js, TypeScript, Tailwind, shadcn/ui |
| Operations | Docker Compose, GitHub Actions |

## Quick start

You need [uv](https://docs.astral.sh/uv/), Docker, a Google API key and DeepSeek V4.1 Flash endpoints on [Modal](https://modal.com).

1. Copy the settings file, then fill in `GOOGLE_API_KEY`, `MODAL_KEY`, `MODAL_SECRET`, `MODAL_BRAIN_BASE_URL`, `MODAL_BASE_URL`,
   `SHOPEASY_JWT_SECRET` (at least 32 bytes) and `SHOPEASY_ADMIN_TOKEN`:

   ```bash
   cp .env.example .env.local
   ```

2. Start everything. The first run creates the shop database and the search index, which takes a few minutes on the
   free Gemini tier. That tier allows 1,000 embeddings a day: past it, help, FAQ and catalog searches fail until it resets:

   ```bash
   docker compose up --build
   ```

3. Open http://127.0.0.1:8080/call, pick a demo customer and start the call. The customer's phone number is on the
   page: Sara asks for it.

| Page | Address |
|---|---|
| Call Sara | http://127.0.0.1:8080/call |
| Manager desk (the password is `SHOPEASY_ADMIN_TOKEN`) | http://127.0.0.1:8080/manager |

The manager desk shows how Sara's calls are going, refunds to approve, customers to call back, and every call with its
recording. Its "Is Sara doing well?" answer needs an AI review of each finished call, which is off by default because it
is paid: set `SHOPEASY_MONITORING_JUDGES=true` to turn it on.

After the first build, start and stop it with the commands below. Your calls and the shop are kept. Add `--build` to the
first one after a code change:

```bash
docker compose up -d
```

```bash
docker compose down
```

An existing Docker shop is never updated. When the demo data changes, `docker compose down -v` makes the next start create a
new one. It also deletes the calls, recordings and refund decisions made in Docker.

If the build cannot find `auth.docker.io`, or Sara reports a technical problem in every call, check your network's DNS first.

Calls use your API keys and are recorded to a local volume. Set `SHOPEASY_RECORD_CALLS=false` to turn recording off.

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
| `backend/shopeasy/observability/` | Call traces, security log |
| `backend/shopeasy/evals/` | Runners, metrics, judges, deploy gate, monitoring |
| `backend/tests/` | Test suite |
| `frontend/` | Call page, manager desk |
| `evals/` | Datasets, golden cases, rubrics, labels, the last gate reports |
| `config/limits.yaml` | Time limits, retries, guardrail values |
| `docs/` | Documentation, and the help-center articles Sara searches (`docs/shop-docs/`) |

## Documentation

| Document | Read it to |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | understand the design and the business rules |
| [Evaluation](docs/evaluation.md) | see how quality is measured, the last results and every gate so far |
| [Security](docs/security.md) | see the guardrails, privacy rules and accepted risks |
| [Runbook](docs/runbook.md) | debug a call, review real calls, ship a change |
| [Decisions](docs/decisions.md) | learn why a choice was made |
| [Failure taxonomy](evals/taxonomy.md) | see how calls fail, the lessons and the open problems |

## Limits

This is a local demo with fictional customers and payments. It has no real login for callers and no cloud deployment.
Sara alone answers in about 1.1 seconds (median). When she needs the brain, the answer starts about 2.6 seconds after the
lookup begins, within the 3.5-second target ([how it is measured](docs/evaluation.md#latency)). Use only made-up customer data.
