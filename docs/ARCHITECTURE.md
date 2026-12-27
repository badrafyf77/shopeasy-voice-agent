# Architecture

How the ShopEasy voice agent works today. The reasons behind each choice are in the [decisions](decisions.md).

## 1. Product

ShopEasy is a fake **general marketplace in Morocco** (cash on delivery + card). Customers talk to **Sara**, a voice agent, from a **browser "call" page**.

| Topic | Decision |
|---|---|
| Languages | **Darija with code-switching (most customers)**, French, English. Sara mirrors the customer's language, register and code-switching. MSA gets an MSA reply. Tamazight and Spanish get a polite offer to switch to Darija, French or English |
| Greeting | Plays Sara's recorded Darija opening ("سَلَام عليكم، معاكم سارة من ShopEasy") with its complete caption and recording notice |
| Persona | Sara, female voice, warm and polite, mirrors the customer's formality |
| Abilities | Order status and tracking · cancel an order · returns · refunds · FAQ/policies · product catalog |
| Out of scope | Address/time-slot change, account questions (these go to a handoff ticket) |
| Human handoff | No live transfer: a **handoff ticket** with a reason code + summary (FR/EN for staff) + "a person will call you back within 24 h, business days 9:00–18:00" |

### Business rules (single source of truth in code + policy data)
- **Cancellation**: only before shipping (pending, confirmed, packed). Cash on delivery → cancelled right after the customer's explicit "yes". Card → cancelled + refund proposal sent to approval. Shipped → refuse at delivery or start a return.
- **Returns**: 7 days after delivery (14 for fashion and shoes). Not returnable: opened beauty/hygiene, underwear, digital codes. Must be unused with original packaging. **Defective items are always returnable within 30 days.** Courier pickup at the customer's address: free if defective, 20 DH otherwise. The fee is deducted from the refund. Refund after inspection.
- **Refunds**: card → back to the card. Cash on delivery → store credit (instant) or bank transfer to an IBAN (RIB), 5–7 days after inspection; the customer chooses. **Every refund needs human approval.** Sara never promises an outcome, only "submitted for approval".
- **Delivery**: free everywhere in Morocco (2–4 business days in the big cities, 3–6 elsewhere). The shop runs on the real date: its servers move every seeded date at start, and evals work on copies moved back to the seed date (2026-12-01), so demo scenarios and evals never drift (decision 0008).
- **Identity**: none for FAQ/catalog. To read orders: the caller gives a phone number, Sara reads back the first name found, the caller confirms. Write actions (cancel, return, refund) need the verified caller's explicit yes; no second factor (decision 0003). 3 failed attempts → handoff ticket.
- **Orders by description** (decision 0006): the caller may describe an order instead of giving its number; the specialists list the caller's orders and match it, asking which one when two or three fit. Orders are spoken as product and date; Sara says an order number only if the caller said it first.

### When Sara hands off (reason codes)
1. Customer asks for a human · 2. identity failed 3 times · 3. legitimate matter out of scope · 4. policy exception request · 5. payment dispute (double charge, charged with no order, missing refund) · 6. delivery problem (a late parcel, after the caller accepts a callback) · 7. escalation (legal threat, strong anger, unresolved after 2 attempts) · 8. safety or fraud · 9. technical failure after a retry · 10. call time limit reached with the issue unresolved.
**Not** handoffs: normal refunds (go to approval), injection attempts (refuse + log; 3 in one call → end the call), unsupported language (offer a switch first).

## 2. Architecture

```
Browser (Next.js) ── /call: mic + voice orb · demo customers · customer inbox
                 ── /manager: overview · refunds · callbacks · calls (admin token)
        │ WebSocket (audio + events)                                       ▲ audio + events
        ▼                                                                  │
┌──────────────────────────── GEMINI LIVE "Sara" (ADK run_live) ───────────────────────────────┐
│ Talks, mirrors the language, collects identity, delegates, relays answers, asks "are you sure?"│
│ Never answers shop facts from its own knowledge.                                              │
│ 7 tools: verify_customer(phone) · confirm_identity(confirmed) · confirm_action(proposal_id,   │
│          confirmed) · transfer_to_human(reason) · callback_status() ·                         │
│          ask_brain(request_en, customer_words, language) → final tool response                │
│          report_security_attempt() → refusal and optional call ending                        │
│ Config: in/out transcription · sliding-window compression · session resumption (GoAway) ·    │
│         automatic VAD · pinned model + fallback (picked by Darija evals)                      │
└──────────────┬───────────────────────────────────────────────────────────────▲───────────────┘
               │ tool calls                                                      │ BrainAnswer (pre-checked)
               ▼                                                                 │
┌──────────────────────────── CODE LAYER (FastAPI backend) ────────────────────────────────────┐
│ CallState · identity state machine · per-call JWT · limits config · call timer               │
│ Output gate on every BrainAnswer: speaking checks + Presidio PII masking                       │
│ Transcript monitor on Live's output · per-call JSONL trace · events to the call page         │
│ LLMs interpret requests; code patterns double-check consent, identity and callback replies   │
└──────────────┬────────────────────────────────────────────────────────────────────────────────┘
               │ ShopBrain.acall(request_en, customer_words, language, call_state)
               ▼
┌──── BRAIN: LangGraph graph inside a dspy.Module ("ShopBrain"), optional fallback provider ─────┐
│ supervisor [DSPy, native tool calling, tool_choice=required] → tool calls: ask_orders ·       │
│            ask_returns_refunds · ask_faq · ask_catalog · ask_customer · hand_off(reason) ·    │
│            for_someone_else(who) · report_injection(evidence)   (decision 0002)               │
│   └─ LangGraph Send → up to 3 specialists in parallel:                                        │
│        Orders        [DSPy ReAct, ≤4 turns]: list_my_orders · get_order · track_delivery ·    │
│                                              propose_cancellation                             │
│        Returns&Refunds [ReAct]: list_my_orders · get_order · get_return_policy ·              │
│                                 propose_return · propose_refund · search_docs                 │
│                                 → RefundReviewer [DSPy CoT]                                   │
│        FAQ           [ReAct]: search_faq · search_docs (help-center docs, 0012)               │
│        Catalog       [ReAct]: search_products(query, category, max_price, in_stock) ·         │
│                               get_product                                                     │
│   └─ merge (code) → BrainAnswer{say, facts, brief, topics, next_action, proposal_id,            │
│                                  handoff_reason}   (call_state: case file + last exchanges, 0011)│
└──────────────┬────────────────────────────────────────────────────────────────────────────────┘
               │ MCP over the internal Docker network, JWT bearer token
               ▼
┌──── mcp-readonly ────────────────────────┐   ┌──── mcp-readwrite (proposals only) ────────────┐
│ orders · deliveries · FAQ · policies ·   │
│ help-center docs (semantic search)       │   │ create proposals · execute a confirmed proposal │
│ catalog (filters + semantic search)      │   │ tickets · notifications (inbox) · audit log     │
└──────────────────────────── SQLite (WAL, shared Docker volume) ─────────────────────────────────┘

Durable refund workflow (LangGraph + SQLite checkpointer, `core/refunds.py`): a confirmed refund waits in
interrupt() until the manager decides (`POST /api/manager/refunds/{id}/decision`, admin token) → fake
payment → customer inbox notification, through system-only MCP tools (list/decide/pay refunds).
Status queryable on later calls through get_order.
```

### Key design choices
- **Gemini Live can only say what it was given.** Live never sees raw data, only `BrainAnswer`s that already passed the code checks. Specialists never execute state changes: they create **proposals**. Only `confirm_action` (code) executes them, after the customer's explicit yes (the brain reads their words first, decision 0010), with code-issued `proposal_id`s and a one-off write token for that order (decision 0003).
- **Tools per call, definitions once**: the specialists' MCP tools are built from the servers' own definitions at import and live on the module (optimizers see them); each call runs on the current `ask_brain`'s MCP session with the caller's read token (a context variable). Proposals the brain reports come only from real `propose_*` results. The output gate runs in the code layer after the brain (`CallTools.ask_brain`).
- **One door (`ask_brain`)**: Live only decides *delegate or not*; the brain's supervisor decides *which* specialists. Fewer Live tools = easier evals and lower latency.
- **Supervisor = real tool calling with no synthesis step**: one LLM call emits 1–3 specialist tool calls (parallel for multi-part requests), and code merges their answers. Agentic, with router-level latency. Guardrail outputs (`hand_off`, `report_injection`) are tools too, because DSPy drops text fields when a model replies with tool calls only (decision 0002).
- **LangGraph is the skeleton, DSPy is every LLM step**: LangGraph handles state, parallel fan-out, `interrupt()` approvals, checkpointing and event streaming. DSPy provides typed Signatures, native tool calling in `ReAct` (DSPy 3.5, `ChatAdapter(use_native_function_calling=True)`), and one program to evaluate (the graph lives inside a `dspy.Module`, decision 0001): the graph is built per call, never stored on the module.
- **No A2A on the call path** (latency, typed contracts, one trace). A2A can be added later as a single edge endpoint for external agents.
- **The brain works in English**: Live sends `request_en` (references resolved) + `customer_words` (verbatim) + `language`. The brain answers with English `say` + exact `facts`, and Live renders the reply in the customer's language, keeping every number exactly.

## 3. Call progress and tool results

Before a new shop lookup, Sara generates one short spoken introduction about the caller's question.
The endpoint and replay runners both require Sara to speak on the current caller turn. A silent request triggers one reminder. If Sara ends the turn after speaking the introduction without retrying, or announces a check and calls no tool at all, a single internal cue asks her to resume. It cannot count as a caller turn or consent. A caller interruption clears the pending reminder. A second silent attempt returns a technical problem without querying the shop or starting the indicator. The guard checks transcript order. Human listening still matters for naturalness and playback.
After a phone lookup, an identity confirmation needs a new caller reply following Sara's speech. The brain reads that reply as yes, no or unclear (decision 0010). Earlier self-identification and an unrelated question do not suffice. Verification resets the introduction check for the pending lookup.
For a long delivery callback offer, Sara receives the full details as reference and is asked to summarize the current status and ask for consent in two short sentences.
After a callback offer or a read-only answer, four seconds without Live output triggers a single internal reminder to speak the result. Speech, a caller interruption, another tool call or call teardown cancels the timer. These reminders neither supply customer words nor advance confirmation state.
The screen shows a filtered topic supplied by Live and the current lookup stage in the
caller's language. Live output during the lookup is muted, and audio is
held until its text starts. Returning the final tool response together prevents
a generated filler timed against a separate pending status from occupying the answer turn.

Sara reports a clear security attempt through `report_security_attempt`. It shares the brain's
injection counter, records at most one strike per caller turn, and skips the lookup.

The brain can return `next_action=offer_callback` with `handoff_reason=delivery_problem`. Sara asks
if the caller wants the callback and calls `transfer_to_human` after acceptance. The backend blocks a
ticket on the offer turn and reuses an existing ticket if the tool is called again (`core/callbacks.py`). The brief can include
a delivery estimate from the selected order's case-file record. Sara uses it for a covered follow-up and
asks the brain if the fact is absent or stale or the caller means another order.

**One call in the backend** (`live/call.py`): each WebSocket gets its own `CallState`, `CallTools`, Sara agent and runner. Code sends Sara a short cue when the call starts (she greets) and at 13 min (she warns). At 15 min code creates a `call_time_limit` ticket and ends the call. After the injection limit, code ends the call once Sara has said goodbye. When the brain hands off, `ask_brain` creates the ticket itself, so Live only relays the callback. The transcript monitor reads Sara's output transcription; code-layer events go to the browser as `call_event` messages.

**Targets (p50 / p95):** end of speech → Live speaks < 0.8 / 1.5 s · tool call → filler < 1.0 / 2.0 s · answer starts: FAQ/catalog < 2.5 / 4 s, orders/refunds < 3.5 / 6 s · longest silence < 3 s.
Measured values are in [evaluation.md](evaluation.md#latency): Sara alone has a median of 1.1 s, and Sara + brain 2.6 s from the start of the lookup to the answer.

## 4. Guardrails

| Layer | Control |
|---|---|
| Minimization | Live receives only masked, minimal `BrainAnswer`s |
| Identity | State machine in code; data tools refuse until verified; write tokens minted only by `confirm_action`, per order (decision 0003); a confirm counts only after a customer turn that follows the question (decision 0005); an action also needs the brain's `confirmed` verdict on the customer's words (decision 0010) |
| Least privilege | Per-call JWT (`call_id`, `customer_id`, scopes read/write, 15 min); MCP takes `customer_id` from the token, never from tool arguments; anonymous token = FAQ/catalog only; read-write server only on the internal network |
| Injection | Sara's `report_security_attempt` and the supervisor's `report_injection` share one backend strike counter. Each caller turn can count once. |
| Policy | Business rules in code; RefundReviewer; proposals + `confirm_action`; human approval for every refund |
| Output gate | Removes lists, markdown, emojis, URLs and competitor names. Presidio masks sensitive data using Moroccan recognizers (phone, CIN, RIB/IBAN and known customer names). Word and sentence limits produce monitoring flags only. |
| Monitor | Same checks on Live's output transcript in real time → flags in the call record + security log; experimental correction cue (off by default) |
| Deploy gate | Golden set + failure-mode thresholds must pass before any change to the Live model, instruction, tools or brain ships ([rules](evaluation.md#what-the-gate-requires)) |

**Limits (one config file):**

| Limit | Value |
|---|---|
| Specialist ReAct turns | 4 |
| Specialists in parallel | 3 |
| `ask_brain` timeout | 20 s per attempt inside 28 s from the caller turn. Retry only with at least 5 s left. On timeout offer a callback and create the ticket after consent. |
| `ask_brain` progress | One contextual introduction before work, then visual progress on actual stage changes until completion or interruption. |
| `ask_brain` per customer turn | 1: a repeat for the same turn gets `already_asked` and runs nothing |
| Call length | warning at 13 min, end at 15 min |
| Calls at the same time | 4; the next caller is told that all lines are busy |
| Injection attempts | the 3rd ends the call |
| Identity failures | 3 → ticket. A "no", an unknown number, another number and an unclear reply each count. |
| Same issue unresolved | 2 technical failures → offer a human (`offer_human` in the tool result) |
| Brain LLM calls per call | 40 |
| One brain LLM request | 8 s, then the request goes to the fallback model (no retry on the same provider) |

Competitors never mentioned: Jumia, Amazon, AliExpress, Temu, Shein, Avito, Electroplanet, Marjane.

## 5. Evaluation system

Five levels, from free unit tests to scored real calls, share one trace format. A deploy gate with 25 golden
cases and ten end-to-end conversations decides whether a change ships. Levels, metrics, judges, datasets and
results are in [evaluation.md](evaluation.md).

**Monitoring of real calls:** the backend wakes a worker after the call footer is written. The worker reads
completed traces, appends code scores and optional judge scores, and retries missing results after a restart.
The manager page, the daily review list and the weekly report all read these scores and the review labels. The manager
page also reads the security log. See the [runbook](runbook.md#2-weekly-review-of-real-calls-l4).

**Versions of Sara:** the overview and the calls can be split by version. A version is a fingerprint of Sara's and the
brain's instructions, the models and the limits. A code-only fix keeps the same version, so each one gathers enough calls
to judge. The backend registers its version at start in `data/logs/versions.txt`, which keeps the numbers when old calls are
deleted.

## 6. Optimization

The brain is one `dspy.Module`, so DSPy optimizers can tune every predictor at once. This has not been done: the
brain runs on hand-written signatures. If `programs/shop_brain.json` exists, the backend loads it at startup.

## 7. Models

Model ids are settings (`.env.example`).

| Role | Default | Used by the last passed gate |
|---|---|---|
| Sara (Live) | `gemini-4-live`, fallback `gemini-3.8-live` (decision 0005) | `gemini-4-live` |
| Supervisor, specialists, reviewer | DeepSeek V4.1 Flash 1214 Fast on Modal, its default reasoning effort (decision 0016) | same |
| Brain fallback | `gemini/gemini-3.8-flash`, used by `FallbackBrain` on a provider outage | none |
| Judges and simulated customers | DeepSeek V4.1 Flash 1214 on Modal, judges pinned to high reasoning effort | DeepSeek V4.1 Flash 1214 on Modal |
| Embeddings | `gemini/gemini-embedding-2` (corpus embedded once, cached) | same |
| Test audio (French, English) | `gemini-3.8-flash-tts` | not used |

## 8. Privacy (Law 09-08 in spirit, fake data only)
Real calls are recorded (one stereo WAV per call in `data/call-audio/`, `SHOPEASY_RECORD_CALLS`, decision 0009) · transcripts stored with PII masked, except phone numbers, in the per-call log, which is also the call's trace (decision 0009); logs and audio kept 30 days (purged at startup and daily), labelled calls kept until deleted · handoff tickets get an after-call staff note (EN + FR, masked) · Gemini free tier may use data for training, so **fake data only** · a real deployment needs the paid tier, HTTPS and proper auth.

## 9. Stack

| Part | Choice |
|---|---|
| Python | 3.12, uv with lockfile, ruff, pytest |
| Voice | Google ADK `run_live` |
| Brain | DSPy 3.5, LangGraph 1.2 (+ SQLite checkpointer for refunds) |
| Tools | two MCP servers |
| Backend | FastAPI: WebSocket and REST |
| Frontend | Next.js (App Router, TypeScript), Tailwind, shadcn/ui |
| Data | SQLite (WAL), deterministic seed: 30 customers, 99 products in 6 categories, about 135 orders, 28 FAQ entries |
| Observability | JSONL trace per call |
| Run | Docker Compose, local only |

## 10. Not included

Cloud deployment, real authentication, telephony, address changes and account changes. These requests go to a
handoff ticket.
