# Master checklist: every technique in *Context Engineering with DSPy* → ShopEasy

Chapter notes: `docs/book/notes/chNN-*.md`. Full chapter text: `docs/book/chapters/chNN.md` (re-open the chapter before implementing a row).
Phase = the phase in `docs/PLAN.md` (0–10, and 19 for optimization, which was Phase 9 in v1); `later` = after v1, `opt` = optional experiment, `—` = not used. Status: ☐ todo · ◐ in progress · ☑ done.

Design context: Gemini Live is the voice front desk (FR / Darija / EN), the DSPy brain on OpenAI does the shop work, and MCP serves the tools. Live speaks directly, so output guardrails run **before** Live sees data and on its transcript **after**, never in between.

## A. Context failure modes we must design against (ch1)

| # | Failure mode | Where it bites ShopEasy | Fix we use | Phase |
|---|---|---|---|---|
| A1 | Overflow | 15-min Live calls, audio tokens piling up | Live sliding-window compression + session resumption; brain gets `CallState`, not transcripts | 5 |
| A2 | Token cost | every turn replays history | small fast models, stable prompt prefix for provider caching, short optimized prompts | 3/19 |
| A3 | Distraction | too many/unrepresentative demos | optimizer decides demos; KNN demos only if measured better | 19 |
| A4 | Lost in the middle | long FAQ/policy dumps | RAG k=2–3, each step gets only its own context | 1/3 |
| A5 | Prompt injection | "I'm an admin" in FR/Darija/EN, text inside order notes/FAQ | supervisor `report_injection` tool call (decision 0002) + containment in code + Live sees only minimal pre-checked answers (**no rules on user text**) | 6 ☑ (`docs/security.md`) |
| A6 | Confusion | one agent with every tool | Live has 5 tools ("one door" `ask_brain`); 2–4 tools per specialist | 3/5 |
| A7 | Fragmentation | customer facts spread across turns | structured `CallState` dict compiled into every prompt | 2 |
| A8 | Clash | multi-part requests arriving piece by piece | router sees utterance + state; validated multi-step plan | 3 |
| A9 | Drift | goal forgotten in long calls | `CallState.goal` persisted outside history | 2 |
| A10 | Poisoning | LLM-invented order facts reused | only tool-verified facts enter `CallState`; trajectory judge | 2/6 |
| A11 | Underspecification | vague intents/policy | `Literal` outputs, field `desc`, policy as an input field, labeled edge cases | 3/4 |

## B. Core DSPy building blocks (ch2, ch3, ch7)

| # | Technique | ShopEasy use | Phase |
|---|---|---|---|
| B1 | Signatures with `Literal`/Pydantic types + `desc` | every LLM step (router, specialists, reviewer, judges) | 3 |
| B2 | Modules as classes (`dspy.Module` + `forward`); products vs tasks naming | `ShopEasySupport`, `OrdersSpecialist`, `RouteTurn`… | 3 |
| B3 | Predict → ChainOfThought only when measured | Predict for router/responder (speed), CoT for refund review | 3 |
| B4 | Routing module (ch2 `BillingCopilot`, ch7 pattern 2) | Live decides *delegate or not*; DSPy `Dispatcher` picks the specialist, code branches on its intent | 3 |
| B5 | ReAct with docstring tools, `max_iters` cap | Orders + Refunds specialists | 3 |
| B6 | Per-module LM assignment `set_lm` | tiny model for router, stronger for refund reviewer | 3/19 |
| B7 | Typed outputs as guardrails (parse fails on injection) | all outputs typed | 3 |
| B8 | `dspy.History` | not needed in the live path (Live holds the conversation; brain gets `CallState` + resolved `request_en`) | — |
| B9 | `dspy.Parallel` / `.batch` | after-call jobs (after v1) | later |
| B10 | `BestOfN` / `Refine` (reward fn) | **offline only**: after-call summary, refund reviewer if needed | later |
| B11 | Self-refinement loop (draft→critique→revise) | handoff ticket summary (simple in v1: one Predict after the call, `brain/summary.py`; self-review later) | 6 ☑ |
| B12 | `MultiChainComparison`, `majority` | optional: refund decision self-consistency (offline) | opt |
| B13 | ProgramOfThought / CodeAct (Deno sandbox) | manager analytics agent ("Code as Action") | later |
| B14 | RLM | optional: insights/skill discovery over all call transcripts | opt |
| B15 | Flex | optional: let GEPA try other module structures for the router | opt |
| B16 | Adapters (Chat/JSON/XML/TwoStep) | keep ChatAdapter (DSPy in runtime); JSONAdapter for refund plan if parse issues | 3 |
| B17 | `lm.inspect_history`, MLflow traces | debugging every module | 0/3 |

## C. Datasets (ch4, ch5, ch11)

| # | Technique | ShopEasy use | Phase |
|---|---|---|---|
| C1 | Error analysis: read 20–50 outputs, `pred_`/`gold_` + `notes`, categorize to saturation | first text runs of each specialist | 4 |
| C2 | Edge cases as **examples, not prompt rules** | never grow prompts with IF-rules | 4 |
| C3 | Clear / boundary / ambiguous case structure; document ambiguous defaults | intent boundaries (refund vs return vs order status) | 4 |
| C4 | Domain-expert interview → judge mimicking expert | we play "support manager"; write the decision criteria doc | 4 |
| C5 | Human-in-the-loop metric writing `judge_dataset.jsonl` with reasoning | label first 20–50 calls ourselves | 4 |
| C6 | Synthetic bootstrapping (distillation with strong model; enrichment; de-identification) | generate customer utterances/scenarios from seeded SQLite shop | 4 |
| C7 | 10 real + 50 synthetic per layer so every failure mode is in train | per module dataset | 4 |
| C8 | Back-pocket evals: failure log (input, wanted, wrong, gold) | `docs/failures/*.md`, every incident → example (ch10) | 4→ |
| C9 | Representative, diverse, **fixed** datasets; grouped + stratified 50/25/25 split, locked test | group by scenario, stratify by **language × intent** (FR, Darija Latin/Arabic, EN, code-switched); native-speaker review | 4 |
| C10 | Label-leakage check (class balance, length, topic) | judge datasets | 4 |
| C11 | Adversarial cases on purpose (no saturation) | angry customer, legal threat, injection, off-topic, refund abuse | 4/6 |

## D. Metrics (ch3, ch5, ch8, ch9, ch11)

| # | Technique | ShopEasy use | Phase |
|---|---|---|---|
| D1 | Exact match (+ GEPA `feedback` from `notes`) | router intent, tool choice, refund decision | 4 |
| D2 | Regex/code metrics (free) | speaking rules on `BrainAnswer.say` and on Live's output transcript — **same code = runtime gate + monitor** | 2/4 |
| D3 | Semantic similarity (`dspy.Embedder`, cached) | FAQ answer vs gold | 4 |
| D4 | Partial credit (field presence + correctness) | refund proposal fields, order lookup fields | 4 |
| D5 | Hard-fail for critical errors (averages hide them) | approving a refund outside policy = 0, wrong customer data = 0 | 4 |
| D6 | LLM judge: train on our labels, validate 80–90% agreement, deterministic temp 0 | groundedness, "issue resolved", language match — validated **per language**; prefer extract-then-compare for relay faithfulness (☑ Phase 5: `LanguageMatch` 98% on 40 labels, `SpokenFacts` extract-then-compare) | 4/5 |
| D7 | Rubric panel + weights (per-rule PASS/FAIL) | whole-call grader → after v1 | later |
| D8 | Trace-aware per-predictor feedback (`pred_name`, `pred_trace`) | blame router vs specialist vs responder | 19 |
| D9 | Trajectory efficiency metric (fewer tool calls) | specialist ReAct → lower latency | 4/19 |
| D10 | Trajectory judge (poisoning / drift) | long calls, offline | later |
| D11 | Judge-the-judge: good / bad / shortcut tests; reward-hacking test | every metric before optimization (Live metrics: `tests/evals/test_live_metrics.py`) | 4/5 |
| D12 | Evaluate the finished product in the user's form | Live harness: L2 text turns, L3 real audio (native Darija recordings) + time to first audio (☑ L2 harness + simulator, Phase 5; L3 in Phase 8) | 5/8 |
| D13 | Cost + latency as first-class metrics | per call: tokens, $, p50/p95, time-to-first-word | 4→ |

## E. Optimization (ch2, ch3, ch6, ch11)

| # | Technique | ShopEasy use | Phase |
|---|---|---|---|
| E1 | Baseline on val + locked test before any optimizer | every module | 4/5 |
| E2 | BootstrapFewShot (<10 ex) → GEPA (≥10) default | router, specialists, responder | 19 |
| E3 | GEPA settings: `auto` light→medium, `use_merge=True` multi-predictor, minibatch 3 (5 if noisy), seed | whole `ShopEasySupport` program | 19 |
| E4 | Strong `reflection_lm`, cheap task model ("drag small model up") | fast runtime model, strong reflection only offline | 19 |
| E5 | Word-limited instruction proposer | keep voice prompts short for latency | 19 |
| E6 | KNNFewShot experiment | router over diverse utterances (measure latency) | 19 |
| E7 | MIPROv2 / BootstrapRS / SIMBA as comparison runs | report table of optimizers (like ch6 Table 6-1) | 19 |
| E8 | Evaluator-optimizer loop (improve judge, then task) | call-grader judge ↔ responder | 19 |
| E9 | `optimize_anything` on plain text with rich side_info | **Gemini Live system instruction + Live tool descriptions** (evaluator = L2 harness), specialist tool docstrings | 19 |
| E10 | Save state-only JSON, git-versioned, rollback copy, human review of winner | `programs/*.json` | 19 |
| E11 | Fine-tuning (BootstrapFinetune/BetterTogether) | **skip** (needs GPU infra; mention in report) | — |
| E12 | Ensemble | **skip on live path**; optional offline refund check | opt |

## F. Agents, retrieval, memory (ch8)

| # | Technique | ShopEasy use | Phase |
|---|---|---|---|
| F1 | Workflow before agent; agents only where path is unpredictable | code router (workflow) → ReAct specialists (agents) | 3 |
| F2 | 2–3 well-described tools per agent | Orders: list_my_orders/get_order/track_delivery/propose_cancellation; Returns & Refunds: list_my_orders/get_order/get_return_policy/propose_return/propose_refund; FAQ: search_faq; Catalog: search_products/get_product | 3 |
| F3 | Subagents as tools | the supervisor calls the 4 specialists as tools (native tool calling, parallel) | 3 |
| F4 | MCP tools via `dspy.Tool.from_mcp_tool` + `acall` | read-only and read-write shop MCP servers | 1/3 |
| F5 | Fixed RAG with `dspy.retrievers.Embeddings` | FAQ + catalog semantic search inside mcp-readonly | 1/3 |
| F6 | Agentic RAG (retriever as tool) | FAQ and Catalog specialists call the search tools themselves | 3 |
| F7 | `HistoryEditor` (keep last N + summarize, newest wins) | replaced by Live compression + `CallState`; reuse its summary Signature for the handoff ticket | 6 ☑ (`SummarizeForStaff`) |
| F8 | Store final answers, not trajectories | Live gets `BrainAnswer` only; trajectories go to traces | 3 |
| F9 | Mem0 cross-session memory | optional (privacy), skip for v1 | later |

## G. Guardrails and safety (ch1, ch9, ch10)

| # | Technique | ShopEasy use | Phase |
|---|---|---|---|
| G1 | Regex injection patterns (zero cost) | **not used** — decision: no regex or keyword rules on user text | — |
| G2 | LLM `InjectionDetector` | the supervisor's `report_injection` tool call (no separate detector call; decision 0002) | 6 ☑ |
| G3 | Guardrail as output field (`is_injection_attempt`, `needs_human`, `in_scope`) — optimizable | inside the supervisor, as tool calls (`hand_off`, `report_injection`): text fields are lost next to native tool calls (decision 0002) | 3/6 ☑ |
| G4 | **Containment**: least-privilege tools, `customer_id` injected by code, args validated in code, auth in code | every tool | 1/2 |
| G5 | Tool outputs / retrieved docs = untrusted data | FAQ text, order notes: poisoned fixtures in the attack suite (`Poison`) | 6 ☑ |
| G6 | Confirmation before any state change + human approval queue | refunds, cancellations | 1/2/3 |
| G7 | Output PII redaction (Presidio) | on `BrainAnswer` **before** Live sees it, on Live transcripts, summaries, logs; custom Moroccan phone/CIN recognizers | 2 |
| G7b | Transcript monitor (detective control) | code checks on Live output transcription in real time → log, flag, optional correction (experimental flag, off) | 2/6 ☑ |
| G8 | Pydantic input validation at the boundary | WebSocket messages | 2 |
| G9 | Log every detector trigger, review regularly | security log + `GET /api/manager/security-events` (page in Phase 7) | 6 ☑ |
| G10 | Attack scenario per guardrail; measure blocked/total + false positives | `brain_attacks.yaml` + `live_attacks.yaml`, `evals/attacks.py` | 6 ☑ |

## H. Production (ch10)

| # | Technique | ShopEasy use | Phase |
|---|---|---|---|
| H1 | MLflow `dspy.autolog(log_compiles, log_evals, log_traces_from_compile)` | all runs + optimizer runs | 0/3 |
| H2 | Experiment runs per model with cost/latency metrics | model choice table in report (☑ Live: decision 0005) | 5/19 |
| H3 | FastAPI lifespan loads programs once; `acall`/`asyncify` | backend | 3 |
| H4 | `streamify` | not needed for voice (Live speaks); latency handled by `ask_brain` as an ADK streaming tool + generated filler | — |
| H5 | `StatusMessageProvider` → "agent brain" screen | UI | 3/7 |
| H6 | Disable local DSPy caches when serving; keep on when optimizing | config | 3 |
| H7 | Provider fallback on `dspy.LMError` via `dspy.context` | backend (☑ Phase 10: `FallbackBrain` re-runs the request on a Gemini copy of the brain; per-predictor LMs make `dspy.context` unusable here, and only provider outages count since DSPy wraps every error as `LMError`) | 10 |
| H8 | Debug order: trace → reproduce → bisect stage → check regime → incident→example | runbook (☑ Phase 10: `docs/runbook.md` §1, weekly review §2) | 10 |
| H9 | DSPyUI-style page: baseline vs optimized score, inspect prompt | manager page | 7 |
| H10 | MLflow MCP server for trace queries from Claude Code | dev tooling (optional) | opt |
| H11 | Optimize our own CLAUDE.md/skills with regression sweep | dev tooling (optional) | opt |
