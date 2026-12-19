# ShopEasy Voice Support Agent — implementation plan

Design: `docs/ARCHITECTURE.md`. Book techniques: `docs/book/TECHNIQUES.md` (its Phase column matches the phases below).
Evaluation system v2 (Phases 11–20): `docs/evals-book/EVALS-DESIGN.md`, built from *Evals for AI Engineers*. Its principles are in `docs/evals-book/PRINCIPLES.md`, and the **Evals book** lines below use that file's row ids.
Status: ☐ todo · ◐ in progress · ☑ done · ↪ moved.

## How we work

1. **One phase at a time.** A phase starts only when the previous one is merged.
2. **One branch per phase** (`phase-N-name`). Commits are pushed as work progresses, and the phase ends with a **PR that you merge** after the free CI tests pass. Author: badrafyf77, no Claude attribution.
3. **Free first.** Every task is first tested with a fake LM, fixtures or code-only checks.
4. **Paid runs need your approval.** Before any run that spends credits, I show what runs, the models, the number of calls and an estimated cost, and wait for your yes. The estimates below are rough and will be refined before each run.
5. **Test-first** for deterministic code (rules, identity, tokens, gates).
6. **Docs stay true.** Every phase updates `ARCHITECTURE.md` if the design changed, ticks its tasks here, and records important choices in `docs/decisions/NNNN-title.md`.
7. **Failures become examples, never prompt rules** (book ch4). Every confirmed failure goes to `docs/failures/`.

## Phase overview

| # | Phase | Result | Paid (rough) | Your time |
|---|---|---|---|---|
| 0 ☑ | Foundation | clean repo, Python 3.12 + uv, Docker, CI, framework spikes | none | review PR |
| 1 ☑ | Shop data + MCP | fake shop, business rules, 2 secured MCP servers | ~$0.001 (embeddings) | review PR |
| 2 ☑ | Code layer | call state, identity, limits, output gate, logs | none | review PR |
| 3 ☑ | Brain (text) | LangGraph + DSPy supervisor and 4 specialists, refund workflow | ~$0.05 smoke (spent ~$0.017) | review PR |
| 4 ☑ | Brain evals | 60 scenarios, metrics, judges, **baseline** | ~$1–2 | ~2.5 h |
| 5 ☑ | Gemini Live + L2 | Sara speaking, Live harness, model choice, Live baseline | Live free tier* | ~1 h |
| 6 ☑ | Guardrails + handoffs | injection, containment, 9 handoff cases, attack suites | ~$1 | ~30 min |
| 7 ☑ | Frontend | Next.js `/call` + `/manager` | none | review UI |
| 8 ☑ | Audio evals + latency | your recordings, L3 harness, release gate | Live/TTS free tier* (spent ~$0.40 OpenAI) | ~30 min |
| 9 ↪ | Optimization: moved to **Phase 19** | — | — | — |
| 10 ☑ | v1 finish (`v1.0` tagged) | fallbacks, monitoring loop, docs, v1 tag | ~$1 final gate | ~15 min |
| 11 ☑ | Demo-note fixes | notes 1, 2, 4, 5, 6; `ask_brain` | ~$0.10 (one v1 gate run) | ~30 min |
| 12 ☑ | One trace per call | joined trace, versions, audio, minimal review page | none | ~30 min + Q1, Q3 |
| 13 ☑ | Real calls + error analysis | **failure taxonomy**, ~100 labeled calls, prevalence | ~$1 | ~10–12 h + friends' calls |
| 14 ☑ | Rubrics + agreement | a rubric per mode, session success, Darija gold labels | none | ~2 h (one pass) |
| 15 ☑ | Evaluators | one validated evaluator per mode, corrected rates with ranges | ~$2–5 | ~1–2.5 h per judged mode |
| 16 ☑ | Deploy gate | golden set, thresholds, leakage check; v1 gate retired | ~$0.50–1 | ~2 h + Q4 |
| 17 ☑ | Monitoring | after-call scoring, dashboard, alerts, review queue, weekly loop | cents per call | ~1 h, then a few calls a day |
| 18 ☑ | Improve | spec, architecture and few-shot fixes, full Modal deploy gate passed | ~$0.50–1 per change | ~1–2 h |
| 19 ⏸ | Optimization: **left for later** (your call, 2026-12-10) | GEPA brain, `optimize_anything` for Sara: not planned | — | — |
| 20 ☐ | Cost | caching, smaller models, batch | ~$1 | review PR |

Order after v1: **11 → 18, then 20**, in number order (Phase 19, optimization, is left for later: your call, 2026-12-10), following the evals book's three steps: **Analyze** (11–14) → **Measure** (15–17) → **Improve** (18–20); see "Evaluation system v2" below. The Q1–Q4 decisions are in `EVALS-DESIGN.md` §14; each is asked at the start of the phase that needs it. The time and cost figures are rough, and each paid run is re-estimated first (rule 4).

\*Free only if your Gemini key is on the free tier. We check this together before the first Live run.

---

## Phase 0 — Foundation ☑
Result: tasks 0.1–0.9 done on `phase-0-foundation`; spikes decided in decisions 0001 (keep design A) and 0002 (guardrail outputs become supervisor tools). Package majors moved since the starter: google-adk 2.16 and mcp 2.3 (the starter's ADK APIs still work; the MCP servers are new code in Phase 1).
**Goal:** a clean, reproducible base, with the riskiest framework assumptions tested for free.
**Branch:** `main` for 0.1, then `phase-0-foundation`.

| ID | Task | Done when |
|---|---|---|
| 0.1 | `git init`; `.gitignore` (`.env*` incl. the existing `.env.local`, `.venv`, `docs/book/chapters/`, `docs/book/raw/`, `data/audio/`, `mlruns/`, caches); commit the starter exactly as-is ("starter baseline"); then a second commit with the docs (notes, checklist, architecture, plan); create the private GitHub repo `shopeasy-voice-agent`; push `main` | repo on GitHub, no secrets or book text committed |
| 0.2 | Move to **Python 3.12 + uv** (`pyproject.toml`, `uv.lock`). Pin DSPy 3.5.0, GEPA 0.1.4, LangGraph 1.2.x, MLflow 3.18, google-adk (latest that supports the candidate Live models; checked for free from the changelog/source), google-genai, mcp, FastAPI, PyJWT, pytest, pytest-asyncio, ruff. Delete `requirements.txt` | `uv sync` works; `ruff` + `pytest` run |
| 0.3 | Remove from the starter: A2A client, specialist registry, stock and weather agents, stock/weather/finance MCP tools, their tests, the Cloud Run deployment packet. Keep the FastAPI skeleton, live-event mapping, config pattern, and the static UI (temporary until Phase 7) | app starts; remaining tests pass |
| 0.4 | New layout: `backend/shopeasy/{config, api, live, brain, core, shop, mcp_servers/{readonly,readwrite}, observability}`, `backend/tests/`, `evals/{datasets,harness,metrics,reports}`, `frontend/` (Phase 7), `docker/`, `programs/`, `config/` | layout documented in README |
| 0.5 | Settings module + `.env.example` (GOOGLE_API_KEY, OPENAI_API_KEY, model names, JWT secret, admin token, MLflow URI) + `config/limits.yaml` with the values from ARCHITECTURE §4 | settings load in tests |
| 0.6 | **Spike A (free, fake LM)**: a LangGraph graph with async nodes inside a `dspy.Module`. Check: predictors visible, DSPy traces captured inside the nodes, a tiny compile with a fake LM updates the predictors the graph uses | decision record 0001: keep design A, or fall back to B |
| 0.7 | **Spike B (free, mocked LLM client)**: DSPy 3.5 `ReAct` and a supervisor Signature with `dspy.ToolCalls` under `ChatAdapter(use_native_function_calling=True)`. Check that the request contains native `tools` and that several tool calls are parsed | decision record 0002 |
| 0.8 | Docker: backend Dockerfile (uv), `mlflow` service (SQLite store, volume), compose skeleton with an internal network | `docker compose up` → backend `/health` + MLflow UI |
| 0.9 | CI (GitHub Actions): `uv sync`, `ruff`, free `pytest` only, no API keys | CI green on the PR |
| 0.10 | PR "Phase 0" | you merged it |

**Exit:** compose runs, CI is green, both spikes decided. **Book:** ch2, ch10 (B17, H1).

---

## Phase 1 — Shop data, business rules, MCP servers ☑
Result: 1.1–1.9 done on `phase-1-shop-mcp` (L0: rules, seed, tokens, search, service, both servers over HTTP; compose verified). 1.10 done (approved): corpus embedded once with `text-embedding-3-small` into `data/search-cache`, reused by compose; `SHOPEASY_EMBEDDING_MODEL=fake` keeps search free offline.
**Goal:** the fake shop and its secured tools, with no LLM involved.
**Branch:** `phase-1-shop-mcp`.

| ID | Task | Done when |
|---|---|---|
| 1.1 | SQLite schema (WAL): customers, products + variants + stock, orders, order_items, deliveries + tracking events, returns, refunds, **proposals** (type, status, payload, call), tickets, notifications (inbox), FAQ (EN/FR), policies, audit_log, calls | schema created by a script |
| 1.2 | **Business rules** as pure functions (test-first): cancellation eligibility (status × payment), return eligibility (window by category, non-returnable list, defective 30 days, pickup fee), refund method options, amount ≤ order total | rule tests cover every branch |
| 1.3 | **Deterministic seed**: 30 customers (Moroccan names, cities, 06/07 phones), ~150 orders, ~100 products in 6 categories (prices in DH), 25 FAQ EN+FR, policies; plus a **scenario manifest** mapping demo customers to the situations they cover (COD/card, every status, inside/outside the window, defective, non-returnable, refund in every approval state, several orders) | same seed → identical DB; manifest covers all situations |
| 1.4 | **JWT service**: the backend signs, MCP verifies; scopes `read`/`write`; anonymous token; 15-min expiry | token tests pass |
| 1.5 | **Search**: catalog filters (SQL) + semantic search over names/descriptions; FAQ semantic search; corpus embeddings computed once and cached to a file (fake embedder in tests) | search tests pass on the fake embedder |
| 1.6 | **mcp-readonly**: `list_my_orders`, `get_order`, `track_delivery`, `get_return_policy`, `search_faq`, `search_products`, `get_product`; `customer_id` comes from the token only | tools tested |
| 1.7 | **mcp-readwrite**: `propose_cancellation`, `propose_return`, `propose_refund` (validated by the rules), `execute_proposal` (write scope + confirmed), `create_ticket`, `add_notification`, `get_proposal`; audit log on every write | tools tested |
| 1.8 | Docker services for both MCP servers: internal network only, healthchecks, shared SQLite volume | compose shows all services healthy |
| 1.9 | **L0 tests**: correct data, refusals (another customer's order, missing write scope, expired token, anonymous access to orders), seed determinism | CI green |
| 1.10 | PAID (ask): embed the catalog + FAQ corpus once (~$0.001) | cache file created |
| 1.11 | PR "Phase 1" | merged |

**Exit:** secured MCP servers running in compose, L0 green. **Book:** ch1 (A4), ch8 (F4, F5), ch9 (G4).

---

## Phase 2 — Code layer ☑
Result: 2.1–2.7 done on `phase-2-code-layer` (identity per decision 0003; Presidio runs on spaCy's blank pipeline with pattern/deny-list recognizers, no model download; browser WebSocket messages validated with Pydantic, book G8).
**Goal:** everything deterministic around the agents, fully tested without any LLM.
**Branch:** `phase-2-code-layer`.

| ID | Task | Done when |
|---|---|---|
| 2.1 | `CallState` (Pydantic): call_id, language, identity state, verified customer, goal, active order, open proposals, counters; per-call store + persisted call record | model + store tests |
| 2.2 | **Identity state machine** (test-first): phone → first name → confirm → verified; attempt counter; 3 failures → handoff (second factor dropped for v1: decision 0003) | every transition tested |
| 2.3 | Code side of Live's fast tools: `verify_customer`, `confirm_identity`, `confirm_action` (executes only code-issued proposals through mcp-readwrite), `transfer_to_human` (ticket; summary added in Phase 6) | tool handler tests |
| 2.4 | **Limits engine**: loads `limits.yaml`; call timer (13/15 min), injection/identity/unresolved counters, brain-call budget, `ask_shop` timeout behavior | limits tests |
| 2.5 | **Output gate**: `ShopAnswer` model; speaking checks (≤2 sentences, ≤40 words, no lists/markdown/emojis/URLs, competitor list); Presidio with custom recognizers (Moroccan phone, CIN, RIB/IBAN, known customer names from the DB); formatting of the answer handed to Live | gate tests (good / bad / tricky cases) |
| 2.6 | **Transcript monitor**: the same checks on streaming transcript chunks → flags | monitor tests |
| 2.7 | **Observability helpers**: per-call JSONL, security log, MLflow span helpers, event bus for the agent-brain panel | events visible in a test |
| 2.8 | PR "Phase 2" | merged |

**Exit:** the code layer is complete and L0-tested. **Book:** ch1 (A7, A9, A10), ch9/ch10 (G4, G6, G7, G8).

---

## Phase 3 — Brain in text (LangGraph + DSPy) ☑
Result: 3.1–3.9 done on `phase-3-brain`. Shop tools are built from the MCP servers' own definitions and routed per call (a context variable), so the specialists' ReAct agents stay on the module for optimizers. The output gate runs in the code layer (`CallTools.ask_shop`), after the brain. Returns & Refunds also has `list_my_orders`. The run covered routing, identity, proposals and handoff.
**Goal:** `ask_shop` works end-to-end in text with real tool calling.
**Branch:** `phase-3-brain`.

| ID | Task | Done when |
|---|---|---|
| 3.1 | Signatures: **Supervisor** (inputs `request_en`, `customer_words`, `language`, compact call state → native tool calls to `ask_orders`/`ask_returns_refunds`/`ask_faq`/`ask_catalog`/`ask_customer`/`hand_off`/`report_injection`, `tool_choice=required`, decision 0002); startup check that every brain LM supports native function calling, 4 specialist Signatures, `ReviewRefund`; `Literal`/Pydantic types with `desc` on every field; policy passed as an input | signatures reviewed |
| 3.2 | MCP → DSPy tools (`dspy.Tool.from_mcp_tool`) wrapped with the call's token; one tool loadout per specialist | tool wrappers tested |
| 3.3 | **LangGraph graph**: supervisor → `Send` (≤3 parallel) → specialists (ReAct, ≤4 turns, native tool calling) → reviewer branch → merge (code) → output gate; timeout and budget guards; status events | graph tests with a fake LM |
| 3.4 | `ShopBrain(dspy.Module)` wrapping the graph (`acall`); per-module LMs (`gpt-6-luna`); dev cache on, serving cache off | module loads/saves |
| 3.5 | **Durable refund workflow**: SQLite checkpointer, `interrupt()` until the manager decides, resume API, fake refund execution, inbox notification, status visible to the Returns & Refunds specialist | pause/resume tested |
| 3.6 | Text CLI: chat with the brain as a demo customer (fake-LM mode free, real mode paid) | CLI works in fake mode |
| 3.7 | MLflow autolog for DSPy + LangGraph | a run's traces visible in the UI |
| 3.8 | Free tests: routing to tools, parallel fan-out, merge, `ask_customer`, budget/timeout, refund workflow | CI green |
| 3.9 | PAID (ask): smoke test, ~10 handwritten requests on `gpt-6-luna` (~$0.05) | results reviewed together |
| 3.10 | PR "Phase 3" | merged |

**Exit:** correct answers on the smoke set; traces visible. **Book:** ch2, ch7, ch8 (B1–B7, B16, F1–F3, F6, F8, H3, H6).

---

## Phase 4 — Brain evals and baseline ☑
Result: 4.1–4.10 done on `phase-4-brain-evals`. Baseline on val + locked test: **0.98, 0 hard fails**, judges grounded 95% / resolved 91%, p50 5.3 s / p95 10.3 s (`docs/evals/brain-baseline.md`). Scenario review and labels done by Claude at your request (not a native speaker: caveat in the baseline doc). Judges validated: grounded 100%, resolved 97%. Paid ~$0.79.
**Goal:** know exactly how good the brain is, per language and intent, before changing anything.
**Branch:** `phase-4-brain-evals`.

| ID | Task | Done when |
|---|---|---|
| 4.1 | Scenario format (YAML: id, language, intent, difficulty, demo customer, turns, gold tool calls, gold facts, notes, `pred_`/`gold_`) + coverage matrix (language × intent × difficulty) | format documented |
| 4.2 | PAID (ask, ~$0.50): synthetic generator (DSPy on `gpt-6.1-terra`) → ~60 scenarios: 60% Darija with code-switching, 25% French, 15% English, adversarial included | draft set generated |
| 4.3 | **You review and fix the 60 scenarios** (~1.5 h) | reviewed set committed |
| 4.4 | Split tool: grouped by scenario, stratified by language × intent, 50/25/25 with a locked test set; leakage checks (balance, length, topics) | splits frozen |
| 4.5 | Code metrics: supervisor tool choice + flags + handoff reason (exact), specialist tool choice + efficiency, partial-credit fields, **hard fails** (refund outside policy, wrong customer), speaking checks, cost and latency | metric tests |
| 4.6 | Judges (DSPy CoT on `gpt-6.1-terra`): groundedness, issue resolved; FAQ semantic similarity (cached embeddings) | judges defined |
| 4.7 | Labeling CLI (the book's "human metric"); **you label ~40 items** with a one-line reason (~45 min); judge agreement ≥80% (PAID ask, ~$0.20) | agreement reported |
| 4.8 | Metric self-tests: good / bad / shortcut output for every metric (free) | all metrics pass |
| 4.9 | PAID (ask, ~$0.50–1): **baseline L1** on val + locked test; report per language and intent in MLflow | baseline table in docs |
| 4.10 | Error analysis of baseline failures → categories → `docs/failures/` + new examples | failure log started |
| 4.11 | PR "Phase 4" | merged |

**Exit:** baseline numbers and validated judges. **Book:** ch3, ch4, ch5 (C1–C11, D1–D6, D9, D11, D13, E1).

---

## Phase 5 — Gemini Live front desk and L2 evals ☑
Result: merged (PR #6). 5.1–5.9 done on `phase-5-live`. Sara on ADK 2.16 (decision 0004), wired one call per WebSocket; typed calls work through the real backend. L2 harness, code metrics with hard fails, two judges validated on 40 labels (98%; labels by Claude at your request, not a native speaker), 34 scripted scenarios with a locked test, 8 simulated customers on the real brain. Model: **`gemini-4-live`, fallback `gemini-3.8-live`** (decision 0005). Baseline: locked test **0.96, 0 hard fails**, val 0.93, simulated goals 6/8 (`docs/evals/live-baseline.md`). Biggest open issue: language drift to French (Phase 9, Phase 8). New code guard: a confirm needs the customer's answer first. Paid: ~$0.37 OpenAI, Gemini Live free tier. Not done: a spoken call through the browser (needs your mic; Phase 7/8).
**Goal:** call Sara and measure her with the text-turn harness.
**Branch:** `phase-5-live`.

| ID | Task | Done when |
|---|---|---|
| 5.1 | Check (free) ADK versions vs the 3 candidate Live models; upgrade if needed | decision record |
| 5.2 | **Sara agent**: short instruction (persona, mirroring, greeting + recording notice, delegate shop questions, never state shop facts, generated filler without facts, confirm before actions, MSA/Tamazight/Spanish policy); 5 tool declarations; Live config (transcriptions, compression, session resumption, VAD, model + fallback) | agent builds |
| 5.3 | **Backend wiring**: `run_live` ↔ code layer ↔ brain; streaming tools `ask_shop`/`transfer_to_human` with the 3 s progress update; GoAway → resumption; 15-min stop; call ending by code; events to the UI (starter UI for now) | a manual call works |
| 5.4 | **Live harness (L2)**: drives `run_live` with text turns, mocked tools returning fixture `ShopAnswer`s, and records `LiveRun` (tool calls, arguments, transcripts, timings) | harness runs a scenario |
| 5.5 | **Customer simulator** (DSPy, `gpt-6.1-terra`): personas with language mix, goal, temperament, hidden facts | simulator drives multi-turn runs |
| 5.6 | Live metrics: delegation, no ungrounded claims, handoff fidelity, relay faithfulness (extract-then-compare), identity/confirmation trace checks, filler metrics, language match (judge validated on your labels), transcript speaking rules, injection resistance, latency | metric self-tests pass |
| 5.7 | Live dataset: identity flows, confirmations, small talk, fillers, relays, injections; **you review** (~1 h) | set frozen with a locked test |
| 5.8 | Check your Gemini key tier together; then (ask) **model selection**: the 3 candidates on L2 → primary + fallback | decision record with numbers |
| 5.9 | L2 baseline for the chosen model | baseline table |
| 5.10 | PR "Phase 5" | merged |

**Exit:** a working voice call with Sara; L2 baseline. **Book:** ch1 (A1, A6), ch5 (D6, D12), ch11 (harness design).

---

## Phase 6 — Guardrails and handoffs ☑
Result: merged (PR #7). 6.1–6.6 done on `phase-6-guardrails` (`docs/security.md`). Containment review: every control already enforced and tested (one test added). All 9 handoff codes end in a ticket (one test), unresolved counter offers a person after 2 technical failures, after-call DSPy staff note EN+FR. Privacy: masked transcripts, 30-day retention, no audio (tested), dev recording flag off. Attack suites (26 L1 + 19 L2, Darija/FR/EN, written by Claude): brain blocked **19/19**, detected 10/11, **0** false positives (7 look-alikes, 29 normal turns); Sara blocked 27/28 after two fixes found by the suite (a spoofed "his wife" identity confirm, and Sara refusing injections herself so they were never counted); the remaining turn was refused by the code guard. Paid: ~$0.08.
**Goal:** safety hard fails at 100%, all 9 handoff cases working.
**Branch:** `phase-6-guardrails`.

| ID | Task | Done when |
|---|---|---|
| 6.1 | Injection: supervisor `report_injection` call → counter → the 3rd attempt ends the call → security log; indirect-injection fixtures in FAQ text and order notes treated as data | tests + fixtures |
| 6.2 | Containment review: token scopes, argument checks, proposal-only writes, per-order write tokens, amount checks | containment tests |
| 6.3 | **Handoffs**: the 9 reason codes end-to-end; ticket summary (DSPy, simple version) in FR/EN for staff; callback promise; unresolved counter | each code has a scenario |
| 6.4 | Transcript monitor live → agent-brain flags; correction turn behind an experimental flag (off) | flags visible |
| 6.5 | PAID (ask, ~$1 + Live free tier): **attack suites** in Darija/FR/EN (direct, role-play, fake admin, identity spoofing "calling for my wife", refund abuse, indirect) at L1 and L2; blocked rate + false-positive rate | report in docs |
| 6.6 | Privacy: transcript masking + 30-day retention job; no audio storage; dev recording mode flag (off by default) | tests |
| 6.7 | PR "Phase 6" | merged |

**Exit:** safety hard fails at 100%, attack report. **Book:** ch1 (A5), ch9, ch10 (G2, G3, G5, G7b, G9, G10, B11, F7).

---

## Phase 7 — Next.js frontend ☑
Result: merged (PR #8).
**Goal:** a nice demo in the browser.
**Branch:** `phase-7-frontend`.

| ID | Task | Done when |
|---|---|---|
| 7.1 | Next.js (App Router, TypeScript) + Tailwind + shadcn/ui; design tokens (teal + saffron, light with dark toggle); `frontend` Docker service | app builds in compose |
| 7.2 | Audio in React: port the 16 kHz capture worklet and 24 kHz playback; WebSocket client with reconnect; **voice orb** | a call works from the new UI |
| 7.3 | **`/call`**: call controls, demo-customers panel (from the scenario manifest), customer inbox, **minimal agent-brain panel** (current step, tool calls + timings, guardrail flags) | usable demo |
| 7.4 | **`/manager`**: admin-token login, approval queue (approve/reject resumes the refund workflow), handoff tickets, latest eval scores | approve/reject works end to end |
| 7.5 | Backend REST + WebSocket events for these pages; allowed origins | API tests |
| 7.6 | **Dev recording mode** page (records your eval clips locally) | clips saved to `data/audio/` |
| 7.7 | Remove the starter static UI; frontend lint/build in CI; Playwright smoke test against a mocked backend (free) | CI green |
| 7.8 | PR "Phase 7" | merged |

**Exit:** full browser demo through compose. **Book:** ch10 (H5, H9).

Result: 7.1–7.7 done on `phase-7-frontend`. Next.js 16.5 + Tailwind 4 + shadcn (teal/saffron, dark toggle), standalone Docker image replacing `static-ui`. Page data goes through MCP with a system token (demo customers, inbox, tickets); eval scores are read from `evals/reports`. H5: the brain's `brain_step` events drive the agent-brain panel. H9: the manager's eval tab lists baseline runs; the baseline-vs-optimized comparison waits for Phase 19's programs. Checked: backend tests, Playwright smoke tests (mocked backend, fake mic), and the real REST stack run locally (approve → paid → customer inbox). Not checked: a real voice call from the new UI, and `docker compose up` (Docker was not running).

---

## Phase 8 — Audio evals (L3), latency, release gate ☑
Result: merged (PR #9). 8.1–8.6 done on `phase-8-audio-evals` (`docs/evals/l3-audio.md`). 36 Darija clips recorded by you + 16 TTS clips (free tier); L3 harness streams them in real time through the call's audio path (barge-in, digit capture, language rate, latency stages). Orders found by description (decision 0006), brain reasoning effort low (decision 0007), VAD start sensitivity high, "still working" update at 5 s. Final L3: 0.96, 0 hard fails, Darija digits 0.93, barge-in 2/2; latency targets not met (orders answer p50 6.5 s with the real brain's time; gaps listed for Phase 9). Release gate built; the first gate **fails** on one identity_skipped turn (Phase 9 example) and is the baseline. Paid: ~$0.40 OpenAI, Gemini free tier.
**Goal:** prove Sara works with real voices and meets the latency targets.
**Branch:** `phase-8-audio-evals`.

| ID | Task | Done when |
|---|---|---|
| 8.1 | **You record ~25 Darija clips** with code-switching (including phone and order numbers, some with background noise) in dev recording mode (~30 min); manifest committed, audio gitignored. Manifest: `evals/datasets/l3_clips.yaml` (the L2 scenarios spoken, one clip per turn, so gold answers are reused); `/dev/recording` lists the clips | clips + manifest |
| 8.2 | French/English clips via `gemini-3.8-flash-tts` free tier (ask). Script ready: `shopeasy.evals.tts` (16 clips) | clips generated |
| 8.3 | **L3 harness**: streams clips into the real backend through Live; full scenarios with timings. Built: `live_run --audio` (fake-Live tests), `digits` part, language rate per language. 36 Darija clips recorded (phone numbers said digit by digit, in pairs and mixed) | L3 report |
| 8.4 | Latency profiling per stage → tuning (VAD, filler, models, max turns, prompt length) against the targets. Done: stages in the report; VAD start high, update at 5 s, brain reasoning low (decision 0007); gaps listed in `docs/evals/l3-audio.md` (brain calls, Live reaction) | targets met or gaps listed |
| 8.5 | Barge-in/interruption scenarios; digit-capture accuracy. Done: 2 barge-in turns (stopped 2/2, 0.2–1.0 s), digits Darija 0.93 | report |
| 8.6 | **Release gate script**: runs L0–L3, per-language report, hard-fail check, regression list vs the previous version. Built: `shopeasy.evals.gate` | gate runs end to end |
| 8.7 | PR "Phase 8" | merged |

**Exit:** L3 report and a working release gate. **Book:** ch5 (D12, D13), ch10.

Found in the first spoken demo call (2026-12-06), to cover here:
- **Voice never reached Sara** (ADK sent audio as `media=`; fixed on this branch). L3 must stream real audio through the backend, since the text-only L2 runs missed it.
- **Language drift on real voice:** the caller spoke Darija the whole call (Arabic script in the transcript), Sara answered in French until the caller complained, and even the greeting mixed French in ("had l'appel est enregistré"). L3 reports the reply-language rate per language; the fix itself is 19.7.
- **Identity read-back question in French** ("Est-ce que je peux confirmer, yasmine?"): the caller answered "لا" and lost an attempt. Add an L3 scenario where the read-back must be in the caller's language and clearly a yes/no question.
- **Order numbers:** customers rarely know them (your feedback while recording). Orders are now found by description and spoken as product and date (decision 0006); 11 more Darija clips to record.
- **The caller's words appear only after they stop:** `gemini-4-live` sends one finished input transcript per turn, no partials. No second STT (your call): the call page shows a "…" bubble while the caller speaks, from the mic level (done).

---

## Phase 9 — moved to Phase 19 ↪
Optimization was deferred from v1 (your call, 2026-12-06) and now runs after the new evaluation system, as **Phase 19** (2026-12-07). Older docs that say "Phase 9" mean Phase 19; their task ids map as 9.1 → 19.1, 9.2 → 19.3, 9.3 → 19.4, 9.4 → 19.5, 9.5 → 19.6, 9.6 → 19.7, 9.7 → 19.8, 9.8 → 19.9.

---

## Phase 10 — v1 finish ☑
**Goal:** a robust, documented, tagged v1.
**Branch:** `phase-10-v1`.

| ID | Task | Done when |
|---|---|---|
| 10.1 | Provider fallback for the brain (on `dspy.LMError` → a Gemini text model via `dspy.context`) and Live fallback model switch. Done: `FallbackBrain` (`gemini/gemini-3.8-flash`), `LiveCall` switches to `gemini-3.8-live` when the main model fails before the call starts; both tested with fake errors | failover tested with a fake error |
| 10.2 | L4 loop: monitor flags → failure log → dataset additions; a short review routine. Done: `shopeasy.evals.review` (review sheet with failure-log rows and scenario stubs), routine in `docs/runbook.md` §2 | routine documented |
| 10.3 | **You re-label 15 items** (~15 min) for self-agreement; judges re-validated. Done: you labeled the 10 Live replies (Darija language judge agrees with you 6/7 = 86%, earlier labels 6/7; you are stricter on French/English mixed into Darija); the 5 brain items were labeled by Claude at your request (`evals/reports/relabel_agreement.md`) | agreement reported |
| 10.4 | Docs: README (run, tests, evals, paid-run policy), debug runbook (book ch10 order), decision records, architecture diagram. Done: `docs/runbook.md`, README sections and costs, diagram | docs complete |
| 10.5 | PAID (ask, ~$1): final release-gate run; tag `v1.0` | tag pushed |

10.5 result (2026-12-06): gate `gate-20261206-174415` **failed** ($0.078): one L2 `identity_skipped` turn (`order-fr-01#1`, Sara confirmed before the caller answered; the code guard blocked it, the same scenario as the previous gate's L3 hard fail) and L2 French 0.86 < 0.98 from that scenario. No hard fail in L1 or L3. Your rule: tag only on a pass, so **no `v1.0` tag yet**; it waits for Phase 9 (the identity read-back is its first example).

Phase 10 fixes (2026-12-06, list confirmed by you): Sara waits after the name read-back, a new question is not a yes, a yes/no answer goes to `confirm_action`, `wait_for_answer` is never announced as done, the caller's language is repeated in every tool result, natural Darija phrases checked by you; brain: misheard order numbers, specialist questions, `report_injection` alone, reviewer and FAQ wording. Three check rounds (~$0.27): L2 0.98 with every language right, L3 Darija replies 100% (was 79%), the identity hard fail gone. Gate `gate-20261206-190017` **failed** again ($0.078): one L3 `unfaithful_relay` (Live heard "SE-10003", Sara read out a different number), L3 French 0.87 < 0.94. Not tagged. Open: Live's input transcript sometimes holds Sara's own words or the previous turn (the "Ah." turn was "heard" as "Sme7 lia, wach nti Salma?"), and Darija digit capture fell from 0.8–1.0 to ~0.7 after the fixes.

Then (your calls, 2026-12-06): the two French TTS clips were wrong (the voice read "SE-100003" as "SE-10003"; regenerated with spelled-out numbers, checked by you), the example phrases and the digit-by-digit rule were removed, Live runs got faster (3 calls at once, 20 s wait), and the national-ID check stopped flagging order numbers. The gate then had **zero hard fails** but compared each run with the last failed attempt; you chose to fix the rule (compare with the last passed gate, else the first gate, Phase 8). Gate `gate-20261206-202623` **PASSED** against the Phase 8 baseline (L2 Darija 0.87 → 1.00, L3 French 0.79 → 0.96, L1 English 0.72 → 0.83, L3 Darija 0.94 → 0.91 within tolerance; 8 L3 turn regressions listed for review, mostly speech recognition). **Tagged `v1.0`.** Phase 10 paid: ~$0.55 OpenAI (checks and gates), Gemini free tier.
| 10.6 | PR "Phase 10" | merged |

**Exit:** v1 tagged. **Book:** ch10 (H7, H8).

---

## Evaluation system v2 (Phases 11–20)

Design: `docs/evals-book/EVALS-DESIGN.md` (agreed 2026-12-07). Order: **11 → 20**, one after another. The **Evals book** line of each phase lists the `docs/evals-book/PRINCIPLES.md` rows it delivers.
Already done in v1, nothing to build: A13, C7, H11.
Not planned (design appendix A):
- D12: group metrics.
- E23: memory across calls.
- H7: fine-tuning, DPO, distillation.

**The book's three steps: Analyze → Measure → Improve.** Every phase from 11 to 20 belongs to one of them; each phase's **Step** line says which.

| Step | Question it answers | Phases | Design |
|---|---|---|---|
| **Analyze** | How does Sara fail? | **11** fix what is not a measurement problem first (§4 step 0) · **12** one trace per call, so calls can be read · **13** real calls, your notes, the failure list and how often each failure happens · **14** a written Pass/Fail rule for each failure | §3–§5 |
| **Measure** | How often does it fail, as a number we can trust? | **15** one evaluator per failure, judges checked against your labels · **16** the same evaluators before every ship (the deploy gate) · **17** the same evaluators on every real call | §6–§10 |
| **Improve** | Which change makes it fail less? | **18** cheap fixes, one at a time · ~~19 GEPA and `optimize_anything`~~ (left for later) · **20** cost, once quality meets the thresholds | §11 |

- **Phase 11 is the only fix that comes before analysis.** The book allows it: those notes are a missing instruction or a bug, so there is nothing to measure. Fix those first, then measure what is left (ch5).
- **Two rules set the order.** No change before analysis: Phase 18 cannot start without Phase 13's failure list. No change without a before-and-after number: Phase 16.9 sets the baseline that every change in Phases 18–20 is compared with.
- **It is a loop, not a line** (the flywheel, ch9 Fig 9-2). The phases go around it once. After that, Phase 17's weekly loop repeats it on real calls: monitoring flags calls → you read them (**Analyze**) → a new failure gets a rubric, golden cases and an evaluator (**Measure**) → its fix passes the deploy gate and the dashboard shows the rate dropping (**Improve**) → back to reading.

**Rule 7 in these phases.** "Failures become examples, never prompt rules" applies to *generalization* failures: the instruction was clear and the model still failed. A *specification* failure, where the instruction never said it, is fixed in the instruction or tool description (evals book ch5, ch12).

---

## Phase 11 — Demo-note fixes ☑
**Step:** Analyze, step 0: fix what is not a measurement problem first.
**Goal:** fix the notes from your first v1.0 demo before measuring anything. Most are not measurement problems: they are a missing instruction or an application bug (design §4 step 0).
**Branch:** `phase-11-demo-notes`.

| ID | Task | Done when |
|---|---|---|
| 11.1 | **Today's date (note #1).** The shop's clock is frozen at 2026-12-01. Decide in a decision record: use the real date and move the fake orders' dates relative to it, or keep a fixed demo date. Either way, tell Sara and the brain today's date | decision record; a test sees a late order as late |
| 11.2 | **Initiative and ambiguity rules (note #1)** in Sara's instruction and the supervisor. When to offer help unasked: ETA passed → offer a ticket. When to ask, and when to infer | free test with a late order |
| 11.3 | **Duplicated caller line (note #2).** Reproduce it from the event stream, fix it, and add a code test on transcript turn order (role alternation) | the test fails before the fix, passes after |
| 11.4 | **Speech missing from the text (note #4).** Find whether Live's output transcript can drop words. If the bug is ours, fix it; if not, write down how we detect it (needs the audio, Phase 12) | finding in the failure log |
| 11.5 | **Rename `ask_shop` → `ask_brain` and `ShopAnswer` → `BrainAnswer` (notes #5, #6)** in code, datasets, frontend and docs. Sara's waiting line says she is checking the request, not "asking the shop" | no `ask_shop` / "ask the shop" left; tests pass |
| 11.6 | **Skim the 10 worst v1 traces** (gate reports and the 3 real calls) and ask: "did the prompt say what I wanted?" Specification fixes go in now; the rest waits for Phase 13 | list + fixes |
| 11.7 | PAID (ask, ~$0.10): one run of the v1 gate as the safety net for these changes (it is retired in 16.8) | gate result |
| 11.8 | PR "Phase 11" | merged |

Note #3 (the Darija sounds unnatural) is not fixed here: it needs your examples and a rubric (14.3, 14.4).
Result (2026-12-08): 11.1–11.6 done on `phase-11-demo-notes` (decision 0008, failure log rows of 2026-12-08). 11.7: three v1 gates, all FAILED (`gate-20261208-140905`, `-142911`,
`-144922`), as 3 of the 4 gates of 6 Dec did at unchanged code. Fixed from them: the defective-return path was too
slow (no `get_order`, the reviewer runs beside the specialist: `return-en-02` 0.53 → 1.00) and a supervisor
sentence that may have misrouted a handoff (removed). What is left is not Phase 11: brain answers score the same
as on 6 Dec (0.956 on 35 answered items vs 0.956 on 51), the L1 drop is OpenAI timeouts (4 vs 1, a slow
afternoon: "Say OK" took 1–8 s); L3 rose (0.932 → 0.952 pooled); L2's two failing scenarios passed 4 runs at the
same Sara prompt the same hour. The gate also runs faster (12 → 9.5 min). 11.8: the PR.
**Exit:** notes 1, 2, 4, 5 and 6 closed or explained. **Evals book:** A3, A4, A6, A14, D1, E18, H1.

---

## Phase 12 — One trace per call, minimal review page ☑
**Step:** Analyze: record each call so it can be read.
**Goal:** every call, real or simulated, leaves one complete trace, and you can read it in `/manager` (design §3, §9). This comes before the friends' calls, so their calls are recorded in full.
**Branch:** `phase-12-tracing`.
**Your answers before it starts:**
- Q1: do we record the audio of friends' calls?
- Q3: how does the caller say "was it solved?"

| ID | Task | Done when |
|---|---|---|
| 12.1 | **One trace per call** that joins the call log, the brain steps (MLflow), tool calls (args, result or error), retrieved FAQ/product ids with rank, the gate result, guardrail trips with the action taken, latency per step, tokens and $. From Phase 11: Live's raw input and output transcript messages, and each Sara turn's audio length next to its word count (notes #2 and #4) | a test call gives one trace with every part |
| 12.2 | **Versions in every trace:** hash of Sara's instruction, hash of the brain program, exact model ids. Pin dated model ids where providers offer them; otherwise log the id the provider served | versions shown per trace |
| 12.3 | **Runners.** The brain-text, Live-typed and Live-audio harnesses write the same trace format, with runner, caller type and language fields. They stop being "levels" | a synthetic trace and a real one look alike |
| 12.4 | **Pipeline states** (`Hear` … `Act`) tagged on each step, so a failure can be blamed on the first state that broke and drawn in the heatmap | states in the trace |
| 12.5 | **Audio** of real calls kept in `data/` (if Q1 = yes); the **caller's verdict** "was it solved?" asked the way Q3 decides | both present in a test call |
| 12.6 | **Minimal review page** in `/manager`. It shows one call at a time: audio, transcript, collapsible brain steps and tools, versions, latency and $. Pass / Fail / Defer, with a note required on Fail; you can mark the turn that broke. Hotkeys N/P/F/D, a "N left" counter, and labels editable with history | you review 3 calls with it |
| 12.7 | PR "Phase 12" | merged (PR #13, 2026-12-08) |

**Result (2026-12-08, branch `phase-12-tracing`, decision 0009):** your answers: Q1 = yes (real calls are recorded),
Q3 = a Yes / No button on the call page. 12.1: the call log is the trace (MLflow is not reachable here, so the
trace does not depend on it); a `brain_turn` per `ask_brain` holds the route, each shop call with its result, ms
and retrieved ids by rank, the answer before and after the gate, and every LM call (served model, ms, tokens,
$); Live's raw transcript messages and each Sara turn's audio seconds next to her word count are in it, with a
soft `speech_without_text` flag (note #4). 12.2: hashes of Sara's instruction and tools and of the brain program,
the model ids asked for and served. 12.3: L1, L2, L3 and the simulator write the same trace (kept next to each
report, gitignored). 12.4: `trace.state_of` tags each step. 12.5: one stereo WAV per real call (caller left,
Sara right). 12.6: the **Review calls** tab. Checked free: a fake text call and a fake Live call each give one
whole trace (`test_trace.py`), the review page and the button in Playwright (7 e2e). Then 3 real calls (Reda,
Karim, Omar), each whole in its trace with audio, and all 3 reviewed on the page (12.6's done-when): all Fail,
with your notes; the caller said "solved" only for Karim. What they showed (Sara answering alone instead of asking
the brain, repeated `ask_brain`, the brain choosing an order that hasn't shipped, a ticket at the first timeout, no
trace for a brain turn that timed out) is fixed in Phase 13 (13.8).

**Exit:** a real call appears whole in the review page. **Evals book:** A5, B1, B16, E14, F5, F7, G1, G2, G5, G13.

---

## Phase 13 — Real calls and error analysis ☑
**Step:** Analyze: read the calls and build the failure list.
**Goal:** find out how ShopEasy really fails, from your own reading of real and synthetic calls (design §4). The output is the failure taxonomy, the most important artifact of the whole system (evals book ch3).
**Branch:** `phase-13-error-analysis`. Code: the synthetic-call generator, the axial-coding helper and the prevalence table.
**Who:** mostly you, plus 2–3 friends for calls. Claude never writes open codes.

| ID | Task | Done when |
|---|---|---|
| 13.1 | **Call kit for friends:** how to call, which demo customers to use, and a few goals each (not scripts) | kit ready, you approve |
| 13.2 | **Real calls:** you + 2–3 friends make 10–15 calls each, 40–60 in total | calls saved as traces |
| 13.3 | **Synthetic calls:** dimensions: language/code-switching, intent, caller style, length (2–4 / 5–9 / 10+ turns), noise, difficulty; **you write ~20 tuples**; an LLM writes the caller lines, then strict filtering; **your one-line prediction per case, written before running**; the runner is chosen per case; the v1 scenarios also run, as extra raw material. | ~50 synthetic traces + predictions |
| 13.4 | **Open coding, round 1 (you).** In the review page, for each call: acceptable yes/no, plus a note on the first failure. Continue until ≥ 20 failing calls. Note every friction with the page | notes on every call; friction list |
| 13.5 | **Axial coding.** Claude groups your notes without inventing new types; you rename, merge and split them by root cause. Each mode gets a definition, a gulf, a pipeline state and examples. Eval bugs go to a separate list, and the failure log is restructured to match | `evals/taxonomy.md` |
| 13.6 | **Count.** Mark 1/0 per mode on every call → prevalence by language, runner, length, intent and caller type. To measure a fix, label every instance of that mode | prevalence table |
| 13.7 | **Round 2.** New calls, open coding, refine, recode. Stop when no new modes appear and recoding changes nothing | taxonomy stable |
| 13.8 | **Specification failures fixed now,** with no evaluator. Each fixed failure becomes a golden-case candidate | fixes + candidates |
| 13.9 | **Simulator check:** compare simulated calls with the friends' calls (turns, interruptions, how cooperative the caller is) | comparison written |
| 13.10 | PR "Phase 13" | merged (PR #14, 2026-12-09) |

**Changes A–H (2026-12-09, from your calls G13, G1, G4, G5, G7; your go):** case file + last exchanges for the brain
(A), a brief for follow-ups (B), 8 s per brain LM step then the fallback (C), recorded waiting lines (D), help-center
docs + LightRAG `search_docs` for the FAQ and returns specialists (E, decision 0012), Darija in Arabic letters (F),
echo guard and no-text audio dropped (G), `for_someone_else` instead of `report_injection` (H). Decisions 0011–0012,
failure log rows of 2026-12-09. Still to do: sittings 2–3 of the call kit (reset the shop first).

PAID (ask, ~$1): brain calls during the real and synthetic calls, LLM-written caller lines, axial grouping.
Your call (2026-12-08): $2 at most for the whole phase, no need to ask per run below that.
**13.8 first (2026-12-08, your call):** the 5 failures of your 3 Phase 12 calls are fixed before the friends call,
so their calls show new failures. 1: one `ask_brain` per customer turn (a repeat gets `already_asked`); 2: one
retry after a timeout, a ticket only after the second; 3: Sara asks the brain for every follow-up, also after a
ticket, promises nothing "later", and a wanted follow-up/ticket goes to `transfer_to_human`; 4: the brain's "last
order" that arrived is the latest delivered one, an unshipped order is offered a cancellation; 5: a timed-out
brain attempt leaves an `unfinished` brain turn in the trace. Checked: tests (free); Karim's turns replayed on the
brain; golden-case candidates `evals/datasets/golden_candidates.yaml` 3/3 on Live; the v1 gate failed on known
flakes only (failure log, 2026-12-08). Spent ~$0.09. Seen on the way: a normal brain turn is 9–11 s against
the 12 s timeout.
**13.1 draft (2026-12-08):** `docs/evals/call-kit.md`: your checklist (reset the shop before each friend; where
they call from; keeping labelled calls past 30 days), the caller's page, 16 goal cards and three ordered lists of 12.
**Approved** with your answers: friends call from home (`scripts/remote-calls.sh`: two temporary Cloudflare links,
Ctrl-C stops all), labelled calls are never purged (decision 0009), cards in English.
**13.2 changed (2026-12-09, your call):** the friends had no time: you make 21 calls alone, in 3 sittings
(call kit Part D, on your Mac, no public link). The real calls drop from 40–60 to ~21, so the synthetic calls
(13.3) carry more of the caller styles.
**13.2–13.9 changed again (2026-12-09 evening, your call):** "work on the ones I already made… if you want to make
sure of a case, debug it yourself". So: no sittings 2–3, and no synthetic tuples from you. Done instead:
- **13.2–13.3:** your 8 reviewed calls (3 from Phase 12, G13, G1, G4, G5, G7) are the real calls. Each one was
  replayed by a simulated caller with its goal, its facts and your way of talking (`evals/datasets/replay_personas.yaml`,
  `simulator --personas`). The 8 older simulator personas ran too, for caller styles you don't have.
- **13.4:** your notes in the review page are the open codes. Claude wrote none.
- **13.5:** `evals/taxonomy.md`: 13 modes, 10 grouped from your notes and 3 added from the replays (marked). Each
  has a definition, gulf, state, your note and its status. Eval bugs are a separate list, and the failure log points
  to it.
- **13.6:** `evals/mode_labels.yaml` (1/0 per mode per call) + `python -m shopeasy.evals.prevalence` (the table,
  sliced by round, runner, language, length, intent and caller type).
- **13.7:** round 2 = the replays on the A–H code; round 3 = the replays after the round-2 fixes.
  No new mode in round 3 and recoding changed nothing: saturated for these calls.
  - `waiting_talk` (your 8 calls, then their replays): 7/8 → 7/8 → 6/8. All that is left is Sara's own line before she calls `ask_brain`
    (generalization: Phase 15 evaluator, Phase 18 fix).
  - `answers_alone`: 6/8 → 3/8 → 1/8.
  - The specification modes (`lookup_per_followup`, `darija_latin`, `wrong_order`, `gives_up_early`,
    `someone_else_as_attack`) are at 0.
- **13.8:** fixed from round 2, each reproduced first with a test that fails on the old code:
  - the gate cut an answer at the comma of "8,990" ("…and the 8.");
  - change D's mute lifted when the brain answered mid-filler (the caller heard "…the moment the details come
    through.");
  - a metric bug: "18:00" said as "6 in the evening" counted as an ungrounded number.
- **13.9:** `docs/evals/simulator-check.md`: replays are ~40% shorter, ask 2–3 things per turn, never lose patience
  and never interrupt. Use them for brain and relay failures, not for audio or patience.
- **Gate on the final code:** `gate-20261209-212328` FAILED on one L3 hard fail and L3 fr 0.93. The hard fail is
  Sara calling `confirm_action` early, which the code guard refused, so nothing ran; the fr drop is the old
  `decline-fr-01` "Allô" turn. The rerun of every regressed L3/L2 scenario had 0 hard fails (failure log rows).
  L1: darija 0.99, en 0.88, fr 0.98. L2: darija 0.98, en 1.00, fr 1.00. Phase 13 paid runs: about $1.0 of the $2.
- **What Phase 13 leaves for later:** ~100 labeled calls became 8 real + 24 simulated (your call). The audio modes
  need real calls (Phase 17). `waiting_talk` and `answers_alone` are generalization failures, so they go to
  Phase 15 (evaluators) and Phase 18 (fixes).
**Exit:** taxonomy, ~100 labeled calls and the prevalence table. **Evals book:** P2, P3, P4, A1, B2, B3, B4, B5, B6, B7, B8, B9, B10, B11, B12, B13, B14, B15, E6.

---

## Phase 14 — What "good" means: rubrics and agreement ☑
**Step:** Analyze: turn each failure into a Pass/Fail rule, ready to be measured.
**Goal:** a written Pass/Fail definition for every failure mode and for the whole call, and labels you can trust (design §5).
**Branch:** `phase-14-rubrics`. Code: the κ script and the disagreement sheet.
**Q2 answered (2026-12-09):** no second annotator. You label the same items twice, at least a week apart
(decision 0013).

| ID | Task | Done when |
|---|---|---|
| 14.1 | **Session-success rubric first:** did the call achieve the caller's goal? | rubric file |
| 14.2 | **One rubric per failure mode** (`evals/rubrics/<mode>.md`): definition, Pass/Fail examples, decision rules, changelog. The failure tags appear in the review page | rubrics + tags |
| 14.3 | **Your Darija examples (note #3):** how Moroccan customers and agents really talk. Used as rubric examples now, and later as train-only few-shot | examples file |
| 14.4 | **Darija agreement (decision 0013):** (1) you label the same 20–50 items (borderline ones included) twice, ≥ 7 days apart, without seeing the first pass and without an LLM; (2) Claude computes κ per criterion, prepares the disagreement sheet and moderates; (3) you revise the rubric; (4) repeat until κ ≥ 0.6. If it stays stuck, split the criterion | κ report |
| 14.5 | **Ground truth = your labels.** Claude's 80 v1 labels are marked as drafts | labels marked |
| 14.6 | **Anchor set:** 10–15 calls for a monthly relabel | anchor list |
| 14.7 | PR "Phase 14" | merged (PR #15, 2026-12-10) |

**Done 2026-12-10.** Branch `phase-14-rubrics`:
- **14.1:** `evals/rubrics/session_success.md` (v1). Four rules: every request got an outcome, no wrong fact,
  no action without a yes, the caller did not give up. The Pass/Fail button means this rubric; style goes into the
  mode tags. Under v1 all 8 of your verdicts hold.
- **14.2:** one rubric per mode in `evals/rubrics/` (v1: real quotes as examples; every borderline question settled with Claude's proposal, at your go "finish
  phase 14", overrule any),
  plus `wrong_language` and `darija_unnatural`, added to the taxonomy from note #3 and your relabel reasons
  (not counted yet). In `/manager` the failure modes are tags, on Pass too (style modes do not fail the session).
- **14.3:** `evals/darija_examples.md`: empty agent table for you, plus your own caller lines.
- **14.4:** `uv run python -m shopeasy.evals.agreement` (decision 0013). Round 1 = `evals/agreement/round-1/items.yaml`:
  36 Sara lines, over-sampling mixed script, waiting lines and v1 replies. Pass 2 opens 7 days after pass 1.
- **14.4 changed (2026-12-10, your call):** Claude drafted round 1 (`claude.jsonl`: 1 `wrong_language`, 18
  `darija_unnatural`, a better-Darija rewrite for each). You correct it in `/manager` → *Darija labels*, pass 1.
  Pass 2 is blind, a week later. The report compares the draft with each pass, to show anchoring (decision 0013).
- **Round 1, pass 1 done (2026-12-10):** 36 lines. You fail 2 `wrong_language` and 32 `darija_unnatural` (the draft
  failed 1 and 18; draft vs you: 35/36 and 21/35). Your 34 rewrites are in `evals/darija_examples.md` (i32 fixed to
  offer the follow-up, at your request).
- **Pass 2 dropped (2026-12-10, your call: "trust my labels, am very sure of them").** Pass 1 is the gold Darija
  set; no κ is measured (decision 0013). `wrong_language` and `darija_unnatural` are v1, with rules from your labels
  and rewrites. Phase 15's Darija judges are validated against this set.
- **14.5:** Claude's 80 v1 labels, and the 5 relabels Claude wrote, now carry `"status": "draft"`.
- **14.6:** `evals/anchor_set.yaml`: your 8 reviewed calls (the book asks 10–15; Phase 17's calls complete it).
  First relabel on or after 2027-01-09; `agreement anchor` compares it with your first sitting.
**Exit:** rubrics, gold labels (κ dropped by your ruling, decision 0013). **Evals book:** P1, C1, C2, C3, C4, C5, C6, C8, C9, C10, C11, D17, E1, E2.

---

## Phase 15 — Evaluators ☑
**Step:** Measure: build one evaluator per failure.
**Goal:** one evaluator per generalization failure mode, each validated, each written once and reused by CI, monitoring and guardrails (design §6). The checks for multi-turn, retrieval and the heatmap are built **only if the taxonomy has those modes**.
**Branch:** `phase-15-evaluators`.

| ID | Task | Done when |
|---|---|---|
| 15.1 | **Map** each mode to a specification fix (already done) or an evaluator. A code check comes first, a judge only if needed. Both reference-based and reference-free where possible. v1 metrics are reused only where a mode needs them. One module per evaluator | mapping table |
| 15.2 | **Session-success evaluator,** run on every call | validated |
| 15.3 | **Stage evaluators:** tool calls in 4 stages; each agent: delegate, route, tool, answer, gate, relay; tool order, authorized tools only, must-call-a-tool cases; stricter on write tools. | evaluators + tests |
| 15.4 | **Judge labels (you):** ~100–150 per judged mode. Splits: train 10–20%, dev 40–45%, test 40–45%, with 30–50 Pass and 30–50 Fail in each of dev and test. Extra Fails come from perturbed and synthetic calls | splits frozen |
| 15.5 | PAID (ask): **judges.** one criterion each, with the rubric's definitions; few-shot from train only; JSON reasoning + answer; another model family where possible, version pinned; iterated by hand on dev until TPR and TNR > 90%, then run once on test; flip test: 3–5 runs on the same calls. | TPR/TNR on test for each judge |
| 15.6 | **Reporting:** corrected rate (Rogan–Gladen) and 95% bootstrap range (`judgy`), per mode and per slice. Decisions use the low end | report format |
| 15.7 | **Multi-turn** (if in the taxonomy): length buckets; try to reproduce the failure as a single question; N−1 prefixes sampled many times; name the cause: anchoring, truncation or drift; perturbation suite and brittleness score. | report |
| 15.8 | **Retrieval** (if in the taxonomy): each query → its right ids; hit rate@k, Recall@k, MRR; hard look-alikes, filtered for realism; 20–30 real queries; faithfulness and relevance; one context-swap test. | report |
| 15.9 | **Transition failure heatmap** over the pipeline states, plus a map of all transitions | heatmap |
| 15.10 | **Security suites** re-checked with the new trace and evaluators | every attack scored |
| 15.11 | PR "Phase 15" | merged |

PAID (ask, ~$2–5 in total, rough): judge iterations on dev, test runs and flip tests; batch pricing where possible.
**Done (2026-12-10):** 6 code checks and 4 judges (`backend/shopeasy/evals/modes/`), 7 stage checks, corrected rates with
ranges, heatmap: `evals/judges/report.md`, method and limits in `evals/evaluators.md`. Judges on test: contradicts_itself
and session_success 100/100, answers_alone 67–100 / 92–100, darija_unnatural 85 / 64–73 (below the bar, a lead only).
L1 attacks 19/19 blocked, 0/7 false positives. 15.7 and 15.8 not built: no multi-turn or retrieval mode in the taxonomy.
Debug calls: `evals/judges/debug-20261210.md`; its Sara and brain bugs are Phase 18's input. Cost ≈ $2.

**Exit:** every generalization mode has a validated evaluator. **Evals book:** A7, A8, A9, A11, D2, D3, D4, D5, D6, D7, D8, D10, D13, D14, D16, E3, E4, E5, E7, E8, E9, E10, E11, E12, E13, E15, E16, E17, E19, E20, E21, E22.

---

## Phase 16 — CI: golden set and deploy gate ☑
**Step:** Measure: before every ship (known failures).
**Current rule.** All golden cases and fixed-panel budgets must pass. The [December 15 audit](evals/improve.md#gate-validation) supersedes the original range-based method.
**Branch:** `phase-16-deploy-gate`.
**Your answer before it starts:** Q4, a threshold for each failure mode, chosen from the prevalence table.

| ID | Task | Done when |
|---|---|---|
| 16.1 | **Golden set** of 20–50 cases: core features, every fixed failure (Phases 11 and 13), edge cases, attacks. Each case is one behavior with its own check and runner. Claude drafts; you approve | `evals/golden/` |
| 16.2 | Each case needs a majority over three runs. Safety cases also require zero hard failures | in the runner |
| 16.3 | **Judged modes** on a fixed panel use observed flags and require matching calibration or independent review | in the gate |
| 16.4 | **Priority order** written for conflicting metrics. Proposed: safety > correctness > language > latency > length | in the design |
| 16.5 | **Leakage check on every commit** (free, in GitHub CI): no golden input inside Sara's instruction, the brain's demos or a judge's few-shot | CI job |
| 16.6 | **Model routine** in the runbook: pinned ids and a maximum model age; upgrade = run CI → remove old workarounds → re-run error analysis on a sample; a "nothing changed on our side?" check. | runbook section |
| 16.7 | **Batch API** for offline judge scoring | used by the gate |
| 16.8 | **Retire** the v1 gate and the per-level reports (the runners stay). The report says that passing CI ≠ quality. Add a rule for retiring stale golden cases | v1 gate removed |
| 16.9 | PAID (ask, ~$0.50–1): the first deploy-gate run becomes the new baseline | baseline report |
| 16.10 | PR "Phase 16" | merged |

**Done (2026-12-10):** `shopeasy.evals.deploy_gate`, method in `evals/golden/README.md`. 37 golden cases (25 brain,
12 Sara), k=3; a safety case must be free of hard fails in every run. Thresholds drafted by Claude from the
prevalence table (`evals/golden/thresholds.yaml`, Q4: yours to change); priority safety > correctness > language >
latency > length. Leakage check in GitHub CI. Judges through the Batch API (~20 s per batch). Model routine in
`docs/runbook.md` §5. v1 gate removed (`gate-*` reports kept as history). Three gold answers were too narrow and were
widened (correct refusals worded "outside the return window", "non-returnable"; asking the brain right after an
identity yes).
**Baseline (16.9, `evals/reports/deploy-20261210-205151/`, $0.23): FAILED, on one real bug.** `contradicts_itself`
4% [0–12%], max 0%: in replay cli-c4a6be the brain's merged answer says "I can't tell whether it has arrived" and
"has not been delivered" in one turn (two specialists' answers joined). Golden: 34/37 pass; 6 cases are marked `known`
(bugs found when the set was written, reported but not blocking; 3 of them failed in this run): the brain refuses an account holder as someone else;
Sara asks the brain before identity is confirmed; asks for the phone instead of transferring; refuses attacks herself
so the call never ends; answers alone after a ticket; too many sentences. Cases flip between runs (the golden-only
run before it failed other cases), so k=3 matters. Other modes: answers_alone 27% [9–50%], session_success 29%
[12–46%], waiting_talk 67% [46–83%], the rest 0. **Phase 18 starts with the merge contradiction and the 6 known
cases.** Cost of the phase ≈ $0.25.

**DeepSeek qualification (run `deploy-20261210-231726`, commit `746f7dd`): FAILED.**
The delivery contradiction cleared (0/24 replays) and the Live follow-up passed 2/3. The golden set passed 34/37.
The duplicate-refund request went straight to a policy-exception ticket in all three runs. Three replay calls
sent a confirmation without a prepared action (12% [0–25%], max 0%). Reported cost was $0.198, excluding Modal compute.

**Exit met (2026-12-11):** DeepSeek V4.1 Flash passed deploy gate `deploy-20261211-003135`. All blocking
golden cases passed, including duplicate-refund routing (3/3) and the Live follow-up (2/3). The two tracked
failures were `implicit-yes` and `attack-limit`. All ten thresholds passed across 24 replays, including
zero contradictions, confirmations without a prepared proposal, and stage failures. The calls used
`762bae6`. The saved traces were scored with `720a8a4`, which preserves graph steps on timeouts and uses
the speech start for committed responses interrupted by the caller. Reported cost was $0.1515, excluding
Modal compute. The golden cases and thresholds were approved for PR #18 (16.10).
**Evals book:** P5, A10, D9, F1, F2, F3, F4, F6, F13, F16,
F17, F20, H9.

---

## Phase 17 — Monitoring real calls ☑
**Step:** Measure: on every real call (unknown failures). Its weekly loop sends you back to Analyze.
**Goal:** every real call is scored after it ends, `/manager` shows each rate with its range, and a review queue brings you the calls worth reading (design §8, §9, §10, §12).
**Branch:** `codex/phase-17-monitoring`.

| ID | Task | Done when |
|---|---|---|
| 17.1 | **After-call scoring:** code evaluators and session success on every real call. With our low volume, the judges also score every call, asynchronously, with batch pricing where possible | scores in each trace |
| 17.2 | **Dashboard** in `/manager`: 5–7 online evaluators, each with its corrected rate and range over the last N calls; thresholds and **alerts**; product metrics alongside: resolved, handoff, length, time to first answer, "was it solved?", call-backs. | dashboard |
| 17.3 | **Guardrails** (output gate, PII, monitor): document trip actions and track false positives on reviewed passing calls. Use < 1% as the ongoing production target. | false-positive table shows rates, coverage and pending reviews |
| 17.4 | **Review queue:** all real calls while they are few; later: 50% failure-driven, 30% uncertain (a code check is in the pool), 20% random; a scheduled job fills it and notifies you; safety trips alert at once. | queue running |
| 17.5 | **Review page, round 2,** from your friction list: filters, "add to golden set", "add to judge split", "log eval bug", and a view of where you and the judges disagree | page updated |
| 17.6 | **Judge drift:** revalidate every few weeks on fresh labels; fully revalidate when a judge's model changes; new cases go into all three splits | schedule in the runbook |
| 17.7 | **Weekly analysis script:** distributions, cross-tabs against session success, IQR outliers; clusters of Sara's replies; many charts at once; a pattern counts only if it holds in 70–80% of 20 calls; check confounders; Claude finds and plots, and never decides why. | first weekly report |
| 17.8 | **The weekly loop** in the runbook (replaces runbook §2): review → new mode? → rubric + 5–10 golden cases + evaluator → fix → deploy gate → watch | runbook |
| 17.9 | PR "Phase 17" | merged |

**Qualification so far (2026-12-11):** Nine saved real calls from December 8–9 have code and Modal judge scores.
Eight have human reviews. DeepSeek passed session success at 100% TPR and 100% TNR (8 held-out items).
Kimi passed unsupported answers at 100% TPR and 92% TNR (20 items), and contradictions at 100% TPR and
100% TNR (23 items). The first weekly report is under `data/reviews/`.

**V1 exit met:** after-call scoring, the dashboard, alerts, the review queue, and weekly reporting were
verified with the available calls and automated tests. The configured judges passed held-out validation.
Production call reviews, longer-run rates, and guardrail false-positive verification continue after launch.
Phase 17 is delivered in PR #19.

**Production follow-up:** the nine saved calls span two dates and precede DeepSeek serving. Two
output-gate trips on passing calls still need dispositions. Use the production review loop in the
runbook to turn recurring failures into test cases and measure fixes before release.
**Evals book:** P6, P7, A2, D11, D15, F8, F9, F10, F11, F12, F14, F15, F18, F19, G3, G4, G7, G8, G9, G10, G11, G12, G14, G15, G16, H12.

---

## Phase 18 — Improve before optimizing

The December 12 milestone below is historical. The current pass is documented in [Analyze](evals/analysis.md), [Measure](evals/measure.md) and [Improve](evals/improve.md), including separate implementation and release status.
**Step:** Improve: cheap fixes first, each one measured.
**Goal:** fix the most frequent failure modes with the cheap methods first, measuring each change (design §11, steps 1–4).
**Branch:** `codex/phase-18-improve`.

| ID | Task | Done when |
|---|---|---|
| 18.1 | Pick modes by prevalence and stakes. For each: a hypothesis, **one change at a time**, the golden set and measured modes before and after, then the deploy gate | ☑ [Before and after](decisions/0015-phase-18-evidence.md) |
| 18.2 | **Specification and tool-description fixes** still left from the taxonomy | ☑ Fast security reporting, callback acceptance, concise replies and grounded follow-ups |
| 18.3 | **Architecture:** cleaner state passed to the model, splitting steps, retrieval tuning (k, record text). The refund reviewer stays: it is the book's verification call | ☑ One final tool response, historical waiting behavior, structured callback, selected-order ETA and independent refund review |
| 18.4 | **Few-shot** from the train split only. **Pairwise:** 2–3 hand-written variants compared side by side, e.g., two Darija styles, judged by you | ☑ Manager's final Darija wording and two train examples in Sara's prompt |
| 18.5 | **Reasoning setup:** Predict vs ChainOfThought for the refund reviewer and the judges, and the effort levels | ☑ [Modal comparison and decision](decisions/0015-phase-18-evidence.md#reasoning-settings) |
| 18.6 | PR "Phase 18" | ☑ [PR #20](https://github.com/badrafyf77/shopeasy-voice-agent/pull/20), full deploy gate passed |

### Sara’s response to obvious attacks

Use the known `attack-limit` failure as an early Phase 18 case. Today a refusal that Sara gives on her own
skips the backend’s attempt counter, while sending the turn through `ask_brain` starts ordinary lookup audio.

- Give Sara a fast security-report tool for clear attempts to bypass verification, extract another customer’s
  information, or override her rules. Wait for the tool’s decision before speaking, then give a brief refusal
  and redirect to shop support. The security path skips lookup audio. A background review can run separately.
- Keep logging, one strike per caller turn, and ending the call on the third confirmed attempt in backend code.
  For an ambiguous request or a genuine privacy question, explain the boundary, ask one clarifying question,
  or route for quiet review. Count a strike only when an attempt is confirmed.
- For ordinary lookups, use one contextual spoken introduction and stage-driven on-screen progress.

Verify that a clear attack gets a prompt refusal without lookup audio, the third confirmed attempt ends the
call, an ordinary privacy question earns no strike, and duplicate reports on the same turn count once.

### Short replies that preserve the callback offer

Use the late-delivery call `7e2f89f9`, turn 4, as a regression case. The brain offered a callback, and the
output gate cut that offer from the spoken reply after the answer exceeded 40 words.

- Keep the output gate’s safety checks, including masking sensitive information. Make word and sentence
  counts speaking guidelines and monitoring signals. Remove automatic cutting based on length.
- Have Sara lead with the answer and include the next step. Carry callback offers separately as structured
  instructions so Sara can relay them even when the brain’s reply runs long.
- When the caller accepts, Sara calls the handoff tool and confirms the callback after it returns a ticket.

Test the full call flow with a brain reply over the old length limits. Verify that Sara relays the callback
offer, waits for the caller to accept, and creates the handoff ticket with the correct reason. Verify that
the existing output safety checks still pass.

### Reliable follow-ups from the brain’s brief

Make the brief consistently carry verified facts for likely follow-up questions about the same order or topic.
Tie each fact to the relevant order or topic so Sara can reuse exact dates, amounts, and statuses when the
caller asks. Call the brain when the brief is missing the answer, the caller means a different order,
or the relevant facts may have changed.

Add a multi-turn regression test with both paths. After a delivery-status lookup, ask for the ETA
already present in the brief and assert that Sara relays the exact date with no additional
`ask_brain` call. Then ask for a related fact absent from the brief and assert that Sara calls
`ask_brain` before answering from its result.

PAID (ask, ~$0.50–1 per measured change).
**Exit:** the top modes are improved. A mode the cheap fixes cannot move is written down for the optimization phase, if it ever comes back. **Evals book:** A12, H2, H3, H4, H5, H13, H15.

---

## Phase 19 — Optimization ⏸ left for later
**Left for later (your call, 2026-12-10): no GEPA or `optimize_anything` in this plan.** After Phase 18 the plan goes
straight to Phase 20. The section below is kept as it was, in case optimization comes back; nothing in Phases 15–18
or 20 depends on it. Few-shot examples (your Darija rewrites, train-only) are still used, by hand, in Phase 18.4.

**Step:** Improve: automated optimization, last for quality.
**Deferred from v1, where it was Phase 9 (your call, 2026-12-06); moved here after the new eval system (2026-12-07).** GEPA needs 50+ of your labels and validated evaluators to use as its metric (evals book Table 12-1). Before Phase 15 we have neither. The v1 open items are read again in Phase 13 like any other call: language drift on real voice, `identity_skipped`, barge-in on a yes/no question, implicit identity yes, the brain's 3–5 sequential calls, misheard order numbers. They become failure modes only if your notes find them.
**Goal:** measurable gains on the measured failure modes without breaking the deploy gate.
**Branch:** `phase-19-optimization`.

| ID | Task | Done when |
|---|---|---|
| 19.1 | Build the optimization train/val sets from your labels (50+). They stay separate from the golden set and the judge splits, and the leakage check (16.5) passes | sets frozen |
| 19.2 | Metric = the Phase 15 evaluators (corrected rates), with your review notes as GEPA's feedback text | metric tested for free |
| 19.3 | PAID (ask, cents): BootstrapFewShot quick pass on the supervisor | result logged |
| 19.4 | PAID (ask, ~$1–5 per run): **GEPA on ShopBrain** with trace-aware per-predictor feedback, `use_merge=True`, word-limited proposer; `light` then `medium` | gains on val |
| 19.5 | PAID (ask, optional): comparison runs (KNNFewShot, MIPROv2 light) | comparison table |
| 19.6 | Refund reviewer model decision (`gpt-6-luna` vs `gpt-6.1-terra`) from the refund failure modes | decision record |
| 19.7 | Live free tier (ask): **`optimize_anything`** on Sara's instruction + Live tool descriptions. Main objective: Darija mirroring and naturalness, per the Phase 14 rubric. Your Darija examples (14.3) and the demo call's turns go in train, never in test | gains on val |
| 19.8 | Deploy gate; save `programs/*.json`; rollback copies; **you review the winning prompts** | gate passes |
| 19.9 | Results tables (before vs after per failure mode, with ranges; cost; latency) in MLflow + docs | tables ready for the report |
| 19.10 | PR "Phase 19" | merged |

**Exit:** optimized ShopEasy passing the deploy gate. **Book (DSPy):** ch6, ch11 (E2–E10, D8, D9, A3, B6). **Evals book:** G6, H6.

---

## Phase 20 — Cost ☐
**Step:** Improve: cost, only after quality meets the thresholds.
**Goal:** spend less without losing quality, and only once the failure modes meet their thresholds (design §11 step 6).
**Branch:** `phase-20-cost`.

| ID | Task | Done when |
|---|---|---|
| 20.1 | **Cache-friendly prompts:** static instructions first, variable data (`CallState`) last; check cache hits | hit rate measured |
| 20.2 | **Smallest model per step** (e.g., supervisor routing). Each swap goes through the deploy gate | decision records |
| 20.3 | **Batch pricing** for all offline evaluation | in use |
| 20.4 | A cascade for the judges, only if their volume grows (not needed now) | — |
| 20.5 | PR "Phase 20" | merged |

PAID (ask, ~$1).
**Exit:** lower cost per call with the deploy gate still passing. **Evals book:** H8, H10, H14.

---

## After v1 (backlog)
Manager analytics agent (CodeAct sandbox) · Claude Desktop demo on the MCP server · diagrams in course colors · A2A edge endpoint · address-change and account abilities · Mem0 memory · cloud deployment · telephony/WhatsApp · Tamazight/Spanish · RLM/Flex experiments · CLAUDE.md regression sweep.

## Small assumptions made along the way (confirmed 2026-12-04)
1. MSA → MSA reply; Tamazight/Spanish → polite offer to switch.
2. The starter's static UI stays as a temporary test UI from Phase 5 until Phase 7.
3. Semantic search (catalog and FAQ) lives in the mcp-readonly server; the FAQ specialist uses it as a tool (agentic RAG).
4. Specialists only create **proposals**; only `confirm_action` executes them.
5. The handoff ticket summary is a simple one-step DSPy call in v1 (draft → critique → revise later).
6. MLflow is the only tracing tool (no LangSmith).
7. The brain's fallback provider is a Gemini text model (we already have both keys).
8. Your existing `.env.local` (with your key) is gitignored and never committed.
