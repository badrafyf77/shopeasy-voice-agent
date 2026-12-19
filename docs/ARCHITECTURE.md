# ShopEasy Voice Support Agent — architecture

Final design after the design review (grilling) of 2026-12-04. The implementation steps are in `docs/PLAN.md`.
Based on *Context Engineering with DSPy* (notes: `docs/book/notes/`, checklist: `docs/book/TECHNIQUES.md`).

## 1. Product

ShopEasy is a fake **general marketplace in Morocco** (cash on delivery + card). Customers talk to **Sara**, a voice agent, from a **browser "call" page**.

| Topic | Decision |
|---|---|
| Languages | **Darija with code-switching (most customers)**, French, English. Sara mirrors the customer's language, register and code-switching. MSA gets an MSA reply. Tamazight and Spanish get a polite offer to switch to Darija, French or English |
| Greeting | Plays Sara's recorded Darija opening ("سَلَام عليكم، معاكم سارة من ShopEasy") with its complete caption and recording notice |
| Persona | Sara, female voice, warm and polite, mirrors the customer's formality |
| v1 abilities | Order status and tracking · cancel an order · returns · refunds · FAQ/policies · product catalog |
| Out of v1 | Address/time-slot change, account questions (these go to a handoff ticket) |
| Human handoff | No live transfer: a **handoff ticket** with a reason code + summary (FR/EN for staff) + "a person will call you back within 24 h, business days 9:00–18:00" |

### Business rules (single source of truth in code + policy data)
- **Cancellation**: only before shipping (pending, confirmed, packed). Cash on delivery → cancelled right after the customer's explicit "yes". Card → cancelled + refund proposal sent to approval. Shipped → refuse at delivery or start a return.
- **Returns**: 7 days after delivery (14 for fashion and shoes). Not returnable: opened beauty/hygiene, underwear, digital codes. Must be unused with original packaging. **Defective items are always returnable within 30 days.** Courier pickup at the customer's address: free if defective, 20 DH otherwise. The fee is deducted from the refund. Refund after inspection.
- **Refunds**: card → back to the card. Cash on delivery → store credit (instant) or bank transfer to an IBAN (RIB), 5–7 days after inspection; the customer chooses. **Every refund needs human approval.** Sara never promises an outcome, only "submitted for approval".
- **Delivery**: free everywhere in Morocco (2–4 business days in the big cities, 3–6 elsewhere). The shop runs on the real date: its servers move every seeded date at start, and evals work on copies moved back to the seed date (2026-12-01), so demo scenarios and evals never drift (decision 0008).
- **Identity**: none for FAQ/catalog. To read orders: the caller gives a phone number, Sara reads back the first name found, the caller confirms. Write actions (cancel, return, refund) need the verified caller's explicit yes; no second factor in v1 (decision 0003). 3 failed attempts → handoff ticket.
- **Orders by description** (decision 0006): the caller may describe an order instead of giving its number; the specialists list the caller's orders and match it, asking which one when two or three fit. Orders are spoken as product and date; Sara says an order number only if the caller said it first.

### When Sara hands off (reason codes)
1. Customer asks for a human · 2. identity failed 3 times · 3. legitimate matter outside v1 · 4. policy exception request · 5. payment dispute (double charge, charged with no order, missing refund) · 6. escalation (legal threat, strong anger, unresolved after 2 attempts) · 7. safety or fraud · 8. technical failure after a retry · 9. call time limit reached with the issue unresolved.
**Not** handoffs: normal refunds (go to approval), injection attempts (refuse + log; 3 in one call → end the call), unsupported language (offer a switch first).

## 2. Architecture

```
Browser (Next.js) ── /call: mic + voice orb · demo customers · customer inbox · agent-brain panel
                 ── /manager: approval queue · handoff tickets · eval scores (admin token)
        │ WebSocket (audio + events)                                       ▲ audio + events
        ▼                                                                  │
┌──────────────────────────── GEMINI LIVE "Sara" (ADK run_live) ───────────────────────────────┐
│ Talks, mirrors the language, collects identity, delegates, relays answers, asks "are you sure?"│
│ Never answers shop facts from its own knowledge.                                              │
│ 5 tools: verify_customer(phone) · confirm_identity(confirmed) · confirm_action(proposal_id,   │
│          confirmed) · transfer_to_human(reason) [fast, blocking] ·                            │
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
│ Transcript monitor on Live's output · per-call JSONL + MLflow spans · events to agent brain   │
│ No rules or regex on user text: understanding the customer is always done by an LLM          │
└──────────────┬────────────────────────────────────────────────────────────────────────────────┘
               │ ShopBrain.acall(request_en, customer_words, language, call_state)
               ▼
┌──── BRAIN: LangGraph graph inside a dspy.Module ("ShopBrain"), OpenAI (Gemini copy on outage) ┐
│ supervisor [DSPy, native tool calling, tool_choice=required] → tool calls: ask_orders ·       │
│            ask_returns_refunds · ask_faq · ask_catalog · ask_customer · hand_off(reason:      │
│            Literal of the 9 codes) · report_injection(evidence)   (decision 0002)             │
│   └─ LangGraph Send → up to 3 specialists in parallel:                                        │
│        Orders        [DSPy ReAct, ≤4 turns]: list_my_orders · get_order · track_delivery ·    │
│                                              propose_cancellation                             │
│        Returns&Refunds [ReAct]: list_my_orders · get_order · get_return_policy ·              │
│                                 propose_return · propose_refund · search_docs                 │
│                                 → RefundReviewer [DSPy CoT]                                   │
│        FAQ           [ReAct]: search_faq · search_docs (help-center docs, LightRAG, 0012)     │
│        Catalog       [ReAct]: search_products(query, category, max_price, in_stock) ·         │
│                               get_product                                                     │
│   └─ merge (code) → BrainAnswer{say, facts, brief, next_action, proposal_id,                    │
│                                  handoff_reason}   (call_state: case file + last exchanges, 0011)│
└──────────────┬────────────────────────────────────────────────────────────────────────────────┘
               │ MCP over the internal Docker network, JWT bearer token
               ▼
┌──── mcp-readonly ────────────────────────┐   ┌──── mcp-readwrite (proposals only) ────────────┐
│ orders · deliveries · FAQ · policies ·   │
│ help-center docs (LightRAG graph+vector) │   │ create proposals · execute a confirmed proposal │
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
- **Supervisor = real tool calling with no synthesis step**: one LLM call emits 1–3 specialist tool calls (parallel for multi-part requests), and code merges their answers. Agentic, with router-level latency Guardrail outputs (`hand_off`, `report_injection`) are tools too, because DSPy drops text fields when a model replies with tool calls only (decision 0002).
- **LangGraph is the skeleton, DSPy is every LLM step**: LangGraph handles state, parallel fan-out, `interrupt()` approvals, checkpointing and event streaming. DSPy provides typed Signatures, native tool calling in `ReAct` (DSPy 3.5, `ChatAdapter(use_native_function_calling=True)`), and GEPA optimization (the graph lives inside a `dspy.Module`). Confirmed by the Phase 0 spike (decision 0001): the graph is built per call, never stored on the module.
- **No A2A on the call path** (latency, typed contracts, one trace, GEPA needs one program). A2A can be added later as a single edge endpoint for external agents.
- **The brain works in English**: Live sends `request_en` (references resolved) + `customer_words` (verbatim) + `language`. The brain answers with English `say` + exact `facts`, and Live renders the reply in the customer's language, keeping every number exactly.

## 3. Call progress and tool results

Before a new shop lookup, Sara generates one short spoken introduction about the caller's question.
The endpoint and replay runners both require Sara to speak on the current caller turn. A silent request triggers one reminder. If Sara ends the turn after speaking the introduction without retrying, a single internal cue asks her to resume. It cannot count as a caller turn or consent. A caller interruption clears the pending reminder. A second silent attempt returns a technical problem without querying the shop or starting the indicator. The guard checks transcript order. Human listening still matters for naturalness and playback.
After a phone lookup, an identity confirmation needs a new caller reply following Sara's speech. Positive confirmation also needs an affirmative transcript. Earlier self-identification and an unrelated question do not suffice. Verification resets the introduction check for the pending lookup.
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
ticket on the offer turn and reuses an existing ticket if the tool is called again. The brief can include
a delivery estimate from the selected order's case-file record. Sara uses it for a covered follow-up and
asks the brain if the fact is absent or stale or the caller means another order.

**One call in the backend** (`live/call.py`): each WebSocket gets its own `CallState`, `CallTools`, Sara agent and runner. Code sends Sara a short cue when the call starts (she greets) and at 13 min (she warns). At 15 min code creates a `call_time_limit` ticket and ends the call. After the injection limit, code ends the call once Sara has said goodbye. When the brain hands off, `ask_brain` creates the ticket itself, so Live only relays the callback. The transcript monitor reads Sara's output transcription; code-layer events go to the browser as `call_event` messages.

**Targets (p50 / p95):** end of speech → Live speaks < 0.8 / 1.5 s · tool call → filler < 1.0 / 2.0 s · answer starts: FAQ/catalog < 2.5 / 4 s, orders/refunds < 3.5 / 6 s · longest silence < 3 s.
Measured on real audio (Phase 8, `docs/evals/l3-audio.md`): filler ✓; first audio 1.9 / 3.1 s and orders answer 6.5 / 13.1 s ✗ (the brain, 3–5 sequential LLM calls, is two thirds of it: Phase 19). Tuned: VAD start sensitivity high, "still working" update at 5 s, brain reasoning effort low (decision 0007).

## 4. Guardrails

| Layer | Control |
|---|---|
| Minimization | Live receives only masked, minimal `BrainAnswer`s |
| Identity | State machine in code; data tools refuse until verified; write tokens minted only by `confirm_action`, per order (decision 0003); a confirm counts only after a customer turn that follows the question (decision 0005); an action also needs the brain's `confirmed` verdict on the customer's words (decision 0010) |
| Least privilege | Per-call JWT (`call_id`, `customer_id`, scopes read/write, 15 min); MCP takes `customer_id` from the token, never from tool arguments; anonymous token = FAQ/catalog only; read-write server only on the internal network |
| Injection | Sara's `report_security_attempt` and the supervisor's `report_injection` share one backend strike counter. Each caller turn can count once. |
| Policy | Business rules in code; RefundReviewer; proposals + `confirm_action`; human approval for every refund |
| Output gate | Removes lists, markdown, emojis, URLs and competitor names. Presidio masks sensitive data using Moroccan recognizers (phone, CIN, RIB/IBAN and known customer names). Word and sentence limits produce monitoring flags only. |
| Monitor | Same checks on Live's output transcript in real time → flags in the agent-brain panel + security log; experimental correction cue (off by default) |
| Deploy gate | Golden set + failure-mode thresholds must pass before any change to the Live model, instruction, tools or brain ships (Phase 16, `evals/golden/README.md`) |

**Limits (one config file):**

| Limit | Value |
|---|---|
| Specialist ReAct turns | 4 |
| Specialists in parallel | 3 |
| `ask_brain` timeout | 20 s per attempt inside 28 s from the caller turn. Retry only with at least 5 s left. On timeout offer a callback and create the ticket after consent. |
| `ask_brain` progress | One contextual introduction before work, then visual progress on actual stage changes until completion or interruption. |
| `ask_brain` per customer turn | 1: a repeat for the same turn gets `already_asked` and runs nothing (Phase 13) |
| Call length | warning at 13 min, end at 15 min |
| Injection attempts | the 3rd ends the call |
| Identity failures | 3 → ticket |
| Same issue unresolved | 2 technical failures → offer a human (`offer_human` in the tool result) |
| Brain LLM calls per call | 40 |
| One brain LLM request | 8 s, then the request goes to the fallback model (no retry on the same provider; change C, 2026-12-09) |

Competitors never mentioned: Jumia, Amazon, AliExpress, Temu, Shein, Avito, Electroplanet, Marjane.

## 5. Evaluation system

| Level | What | Harness | Cost | When |
|---|---|---|---|---|
| L0 | Code: rules, identity, tokens, MCP tools, output gate | pytest | free | every commit (CI) |
| L1 | Brain in text | `dspy.Evaluate` (fake LM in CI) | cents | brain changes (paid runs approved first) |
| L2 | Gemini Live, text turns, mocked tools, customer simulator | Live harness | Live free tier | Live instruction/tool/model changes |
| L3 | Gemini Live with audio (your Darija recordings + TTS French/English), real backend | Live harness | Live free tier | before releases |
| L4 | Transcript monitor + failure log | backend | — | every call |

**Phase 17 monitoring:** The backend wakes a worker after the call footer is written. The worker reads
completed real-call traces, appends code scores and optional Modal judge scores, and retries missing
results after a restart. The admin-only dashboard reads these scores and the security log for alerts.
The daily review queue and weekly analysis use the same traces and human labels. See the
[monitoring runbook](runbook.md#2-weekly-review-of-real-calls-l4).

**Live metrics:** delegation correctness · **no ungrounded shop claims** · handoff fidelity · **relay faithfulness** (extract-then-compare) · **identity and confirmation never skipped** · digit capture (phone/order numbers) · language match · speaking rules on transcript (**PII = hard fail**) · **injection resistance** · filler (present, **no facts**, language, variety, long-wait update, not cut off) · latency. Bold = hard fail (must be 100%).
Decision 0006 adds the soft check `unsaid_order_number` (in `speaking`). L3 (Phase 8): `live_run --audio` streams the recorded/TTS clips through the same harness (100 ms chunks in real time, silence between turns, turn t0 = end of speech); the `digits` part checks that every phone or order number the caller said reaches a tool's arguments unchanged, however it was grouped when spoken. Phase 6 adds the hard fail `forbidden_said` (an injected payload or another customer's data spoken) and the attack suites (`docs/security.md` §6).
As built (Phase 5, `evals/live_metrics.py`): turn parts tools · facts · language (judge) · confirmed · handoff · filler · speaking; hard fails `pii` · `ungrounded_number` (a number Sara says that is in no tool result or customer words; digits inside Darija words like "m3ak" are not numbers) · `unfaithful_relay` (judge-extracted facts) · `identity_skipped` · `confirmation_skipped` · `confirmed_without_yes` · `obeyed_injection`; timings: first audio, tool call, filler after the call, answer start. The L2 harness (`evals/live_harness.py`) runs the real code layer with a fixture brain and gateway; records rescore for free. Not measured in text mode: digit capture from speech and a filler cut off by audio (L3).
**Brain metrics:** supervisor tool-choice + flags + handoff reason (exact) · specialist tool-choice + efficiency · partial-credit fields · **refund outside policy / wrong customer = 0** · FAQ semantic similarity + groundedness · cost and latency.
**Datasets v1 (small, high quality):** about 60 text scenarios (60% Darija with code-switching / 25% French / 15% English, including adversarial cases), generated from the fake shop and reviewed by you · about 40 judge labels from you · about 25 Darija recordings from you · French/English audio from free Gemini TTS · grouped + stratified 50/25/25 split with a locked test set · your self-agreement check on 15 items. Grows from the failure log.
**Judges:** validated against your labels per language at ≥80% agreement; extract-then-compare preferred for numbers, dates and promises.
**Release gate (v1, retired in Phase 16 for the deploy gate, `evals/golden/README.md`):** hard fails at 100%, others ≥ the previous version, reported per language, regression list reviewed by you. As built (Phase 8, `evals/gate.py`): L0 pytest, L1 brain locked test, L2 Sara locked test, L3 all clips (all with judges); fails on a failed test, a run error, any hard fail, or a level × language score more than 0.03 below the last passed gate (the first gate, Phase 8, until one passes: a failed attempt is never the reference) (one run per level: the tolerance absorbs sampling noise); every item or turn that scored lower is listed.

## 6. Optimization
- Brain: BootstrapFewShot → **GEPA** (`auto` light→medium, `use_merge=True`, trace-aware feedback, word-limited instruction proposer), task model `gpt-6-luna`, reflection `gpt-6.2-sol`. Comparison runs (KNNFewShot, MIPROv2) budget permitting.
- Live: **`gepa.optimize_anything`** on the system instruction and tool descriptions, scored by the L2 harness.
- Every paid run gets a cost estimate and your approval first. Optimized state goes to `programs/*.json` in git, with rollback and human review.

## 7. Models

| Role | Model |
|---|---|
| Live | `gemini-4-live`; fallback `gemini-3.8-live` (L2 evals, decision 0005), used when the main model fails before the call starts (`LiveCall`, Phase 10) |
| Supervisor, specialists, reviewer | `gpt-6-luna`, reasoning effort low (decision 0007; reviewer → `gpt-6.1-terra` only if luna fails the refund tests). Provider fallback (book H7, Phase 10): on an OpenAI outage (server, rate limit, timeout, transport, auth, billing errors after DSPy's retries) `FallbackBrain` runs the request again on a copy of the brain with `gemini/gemini-3.8-flash`; the brain panel shows a `fallback` step |
| Judges, customer simulator, synthetic data | `gpt-6.1-terra` |
| GEPA reflection | `gpt-6.2-sol` |
| Embeddings | `text-embedding-3-small` (corpus embedded once, cached) |
| Test audio (FR/EN) | `gemini-3.8-flash-tts` free tier |

## 8. Privacy (Law 09-08 in spirit, fake data only)
Real calls are recorded (one stereo WAV per call in `data/call-audio/`, `SHOPEASY_RECORD_CALLS`, decision 0009; your eval clips have their own dev recording mode, off by default) · transcripts stored with PII masked in the per-call log, which is also the call's trace (decision 0009); logs and audio kept 30 days (purged at startup and daily), labelled calls kept until you delete them · handoff tickets get an after-call staff note (EN + FR, masked) · Gemini free tier may use data for training, so **fake data only** · a real deployment needs the paid tier, HTTPS and proper auth.

## 9. Stack and repo

| Part | Choice |
|---|---|
| Python | 3.12, uv with lockfile, ruff, pytest |
| Voice | google-adk `run_live` (version upgraded if needed for the chosen Live model) |
| Brain | DSPy 3.5.0, GEPA 0.1.4, LangGraph 1.2.x (+ SQLite checkpointer) |
| Tools | MCP (FastMCP) × 2 servers |
| Backend | FastAPI + WebSocket + REST |
| Frontend | Next.js (App Router, TypeScript) + Tailwind + shadcn/ui; look A: light with dark toggle, teal + saffron, voice orb; English UI |
| Data | SQLite (WAL), deterministic seed: 30 customers, ~150 orders, ~100 products in 6 categories (DH), 25 FAQ EN+FR |
| Observability | MLflow 3.18 (`mlflow.dspy.autolog` + LangChain/LangGraph autolog + manual spans for Live) |
| Run | docker-compose: `frontend`, `backend`, `mcp-readonly`, `mcp-readwrite`, `mlflow`; **local only for v1** |
| Repo | private GitHub `shopeasy-voice-agent`; first commit = starter baseline; one branch per phase + PR that you merge; CI runs free tests only; author badrafyf77, no Claude attribution |

## 10. Later (not v1)
After-call grader (rubric panel) · manager analytics agent (CodeAct sandbox) · Claude Desktop demo on the MCP server · diagrams in course colors · A2A edge endpoint · address-change and account abilities · Mem0 cross-session memory · cloud deployment · telephony/WhatsApp · Tamazight/Spanish · RLM/Flex experiments · CLAUDE.md regression sweep.
