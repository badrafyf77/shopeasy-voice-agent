# ShopEasy Voice Support Agent — implementation plan

Design: `docs/ARCHITECTURE.md`. Book techniques: `docs/book/TECHNIQUES.md` (its Phase column matches the phases below).
Status: ☐ todo · ◐ in progress · ☑ done · ⏸ deferred.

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
| 9 ⏸ | Optimization (deferred) | GEPA brain, `optimize_anything` for Sara | ~$3–15 total, per run approval | ~1 h review |
| 10 ☑ | v1 finish (`v1.0` tagged) | fallbacks, monitoring loop, docs, v1 tag | ~$1 final gate | ~15 min |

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
Result: 3.1–3.9 done on `phase-3-brain`. Shop tools are built from the MCP servers' own definitions and routed per call (a context variable), so the specialists' ReAct agents stay on the module for optimizers. The output gate runs in the code layer (`CallTools.ask_shop`), after the brain. Returns & Refunds also has `list_my_orders`. Smoke review: `docs/evals/phase3-smoke.md`.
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

Result: 7.1–7.7 done on `phase-7-frontend`. Next.js 16.5 + Tailwind 4 + shadcn (teal/saffron, dark toggle), standalone Docker image replacing `static-ui`. Page data goes through MCP with a system token (demo customers, inbox, tickets); eval scores are read from `evals/reports`. H5: the brain's `brain_step` events drive the agent-brain panel. H9: the manager's eval tab lists baseline runs; the baseline-vs-optimized comparison waits for Phase 9's programs. Checked: backend tests, Playwright smoke tests (mocked backend, fake mic), and the real REST stack run locally (approve → paid → customer inbox). Not checked: a real voice call from the new UI, and `docker compose up` (Docker was not running).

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
- **Language drift on real voice:** the caller spoke Darija the whole call (Arabic script in the transcript), Sara answered in French until the caller complained, and even the greeting mixed French in ("had l'appel est enregistré"). L3 reports the reply-language rate per language; the fix itself is 9.6.
- **Identity read-back question in French** ("Est-ce que je peux confirmer, yasmine?"): the caller answered "لا" and lost an attempt. Add an L3 scenario where the read-back must be in the caller's language and clearly a yes/no question.
- **Order numbers:** customers rarely know them (your feedback while recording). Orders are now found by description and spoken as product and date (decision 0006); 11 more Darija clips to record.
- **The caller's words appear only after they stop:** `gemini-4-live` sends one finished input transcript per turn, no partials. No second STT (your call): the call page shows a "…" bubble while the caller speaks, from the mic level (done).

---

## Phase 9 — Optimization ⏸
**Deferred (your call, 2026-12-06):** you will research how to build the evaluation and optimization datasets first, then run GEPA. Phase 10 went ahead without it, so v1 ships the unoptimized programs. Open items waiting for this phase (all in `docs/failures/README.md`): language drift on real voice (L3 Darija 0.79–1.00), `identity_skipped` (the gate's one hard fail), barge-in on a yes/no question, implicit identity yes, the brain's 3–5 sequential calls (latency), misheard order numbers.
**Goal:** measurable gains on the locked test without breaking the gate.
**Branch:** `phase-9-optimization`.

| ID | Task | Done when |
|---|---|---|
| 9.1 | Assemble the optimization sets from Phases 4–8 (train/val; the locked test stays untouched) | sets frozen |
| 9.2 | PAID (ask, cents): BootstrapFewShot quick pass on the supervisor | result logged |
| 9.3 | PAID (ask, ~$1–5 per run): **GEPA on ShopBrain** with trace-aware per-predictor feedback, `use_merge=True`, word-limited proposer; `light` then `medium` | gains on val |
| 9.4 | PAID (ask, optional): comparison runs (KNNFewShot, MIPROv2 light) | comparison table |
| 9.5 | Refund reviewer model decision (`gpt-6-luna` vs `gpt-6.1-terra`) from the refund metrics | decision record |
| 9.6 | Live free tier (ask): **`optimize_anything`** on Sara's instruction + Live tool descriptions (L2 evaluator); specialist tool docstrings (tool-choice metric) | gains on L2 |
| 9.7 | Locked-test evaluation + release gate; save `programs/*.json`; rollback copies; **you review the winning prompts** | gate passes |
| 9.8 | Results tables (baseline vs optimized vs locked test, cost, latency) in MLflow + docs | tables ready for the report |
| 9.9 | PR "Phase 9" | merged |

**Exit:** optimized v1 passing the gate. **Book:** ch6, ch11 (E2–E10, D8, D9, A3, B6).

From the first spoken demo call (2026-12-06): 9.6 must target **Darija mirroring on real voice** (greeting included) as its main objective, using the Phase 8 L3 language numbers, and add the demo call's turns (Darija in, French out) as optimization examples, not test cases.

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

## After v1 (backlog)
After-call grader (rubric panel) · manager analytics agent (CodeAct sandbox) · Claude Desktop demo on the MCP server · diagrams in course colors · A2A edge endpoint · address-change and account abilities · Mem0 memory · cloud deployment · telephony/WhatsApp · Tamazight/Spanish · RLM/Flex experiments · CLAUDE.md regression sweep.

## Small assumptions made along the way (confirmed 2026-12-04)
1. MSA → MSA reply; Tamazight/Spanish → polite offer to switch.
2. The starter's static UI stays as a temporary test UI from Phase 5 until Phase 7.
3. Semantic search (catalog and FAQ) lives in the mcp-readonly server; the FAQ specialist uses it as a tool (agentic RAG).
4. Specialists only create **proposals**; only `confirm_action` executes them.
5. The handoff ticket summary is a simple one-step DSPy call in v1 (draft → critique → revise later).
6. MLflow is the only tracing tool (no LangSmith).
7. The brain's fallback provider is a Gemini text model (we already have both keys).
8. Your existing `.env.local` (with your key) is gitignored and never committed.
