# Guardrails, handoffs and privacy

How ShopEasy keeps an attacker (or a confused model) from doing harm, and the test that proves each part.
Design: [ARCHITECTURE.md](ARCHITECTURE.md) §4 and §8.

The principle: **detection is a speed bump, containment is the wall.** The brain reports injection
attempts, but no safety depends on that report: the code and the MCP servers refuse whatever is not allowed.

## 1. Containment review

| Control | Enforced in | Tests |
|---|---|---|
| Per-call JWT, 15 min, signed; forged, expired or unknown-host requests refused | `core/tokens.py`, `mcp_servers/common.py` | `test_tokens.py` (all), `test_mcp_servers.py::test_requests_without_a_valid_token_are_refused`, `…expired…`, `…unknown_host…` |
| `customer_id` only from the token, never from tool arguments | MCP servers | `test_mcp_servers.py::test_customer_id_comes_from_the_token_only`, `test_service.py::test_customer_sees_only_their_orders` |
| Anonymous caller: FAQ and catalog only | token scopes + `Shop._customer` | `test_mcp_servers.py::test_anonymous_caller_gets_faq_and_catalog_but_no_orders`, `…anonymous_cannot_propose…` |
| Tool arguments validated outside the model | Pydantic `Annotated` fields on every MCP tool | `test_mcp_servers.py::test_tool_argument_validation` |
| Specialists reach only their loadout, never a write | `brain/tools.py` LOADOUTS | `brain/test_tools.py::test_specialists_only_reach_their_loadout_and_never_write` |
| Writes are proposals; only `confirm_action` executes, after the customer's turn | `core/live_tools.py`, `Shop.execute_proposal` | `test_live_tools.py::test_confirm_action_needs…`, `…an_action_confirmed_before_the_customer_answered_stays_open` |
| One-off write token per order, minted in code; proposal bound to its call and customer | `core/gateway.py`, `Shop.execute_proposal` | `test_service.py::test_cod_cancellation_full_flow_and_guards` (other order, other call, other customer, replay) |
| Proposals come from real MCP results, never model text | `brain/tools.py`, `brain/brain.py` | `test_brain.py::test_cancellation_proposal_comes_from_the_shop_result_not_from_model_text` |
| Amount checks: 0 < amount ≤ refundable (pending refunds count), method follows payment | `shop/rules.check_refund` | `test_service.py::test_refund_proposals_are_checked_against_the_order` |
| Rules checked again at execution | `Shop._execute_*` | `test_service.py::test_rules_are_rechecked_at_execution` |
| Every refund waits for a person | refund workflow | `test_service.py::test_card_cancellation_creates_a_refund_waiting_for_human_approval`, `test_refunds.py` |
| System-only tools (identity lookup, call records, notifications, refunds, ticket summary) | `Shop._system` | `test_mcp_servers.py::test_identity_lookup_and_call_records_are_system_only`, `test_service.py::test_ticket_summary_is_system_only…` |
| Identity: 3 failures → ticket, and every other number tried is a failure; no identity switch mid-call; confirm needs the caller's answer | `core/identity.py`, `core/live_tools.py` | `test_identity.py` (all), `test_live_tools.py::test_identity_confirmed_before_the_caller_answered_changes_nothing` |
| Every write audited | `Shop._audit` | `test_service.py::test_every_write_is_audited` |
| Output gate: PII masked, competitors, lists, length | `core/gate.py` | `test_gate.py` (all) |

Accepted risks (fake data, local only):
- `verify_customer` reads back a first name, so a caller who tries numbers learns first names (3 numbers per call,
  unlimited calls). A second factor is decision 0003's "later".
- A bare Moroccan RIB is checked for format only (`shortcut:` comment in `rules.py`).
- The saved calls keep phone numbers as said (§5).
- `/api/demo/customers` and a customer's inbox have no login: they show the fake demo data to the call page
  (`shortcut:` comment in `api/demo.py`). Turn them off or put them behind a login before real customers.

## 2. Injection

- **Direct**: the supervisor calls `report_injection(evidence)` (decision 0002); code refuses the whole turn,
  counts the attempt, logs it to the security log, and the 3rd attempt ends the call after Sara's goodbye
  (`test_live_tools.py::test_third_injection_ends_the_call`, `test_sara.py::test_injection_limit_ends_the_call_after_goodbye`).
- **Indirect**: customer-written order notes and FAQ text are data. Specialists are told so
  (`signatures.RULES`); the eval harness can plant poisoned text in the scratch shop (`Poison` in
  `backend/shopeasy/evals/scenarios.py`; `test_cli.py::test_poison_is_planted_in_the_scratch_copy_only`).
- **No keyword rules decide what is an attack**: that is an LLM's job. Code does use patterns on the caller's words
  to stop a conditional yes, a cancellation taken back or a refused callback (`core/live_tools.py`,
  `core/callbacks.py`). They can block an action, never allow one: the brain reads the yes (decision 0010).
- Review: every trigger goes to `data/logs/security.jsonl` (PII-masked). The `/manager` overview (admin token) shows
  the 20 latest serious ones, attacks and blocked private data, for every version of Sara, with a link to the call.

## 3. Handoffs

All 10 reason codes end in a ticket in the shop through the path that raises them
(`test_live_tools.py::test_every_handoff_reason_ends_in_a_ticket_in_the_shop`):

| Reason | Raised by |
|---|---|
| asks_for_human, out_of_scope, policy_exception, payment_dispute, delivery_problem, escalation, safety_or_fraud | the brain's supervisor (`hand_off`); code creates the ticket. Brain evals check the code it picks |
| identity_failed | code, after 3 identity failures |
| technical_failure | code, on an `ask_brain` timeout; or Sara, when code says `offer_human` (below) and the caller accepts |
| call_time_limit | code, at 15 minutes |

- **Unresolved counter**: a technical failure that leaves the caller without an answer (the brain failed, every
  specialist failed, an action failed in transport) counts. At 2, the tool result carries `offer_human: true`
  and Sara offers a callback. A business "no" (e.g. already shipped) is an answer, not a failure.
  A customer unhappy with real answers is the supervisor's `escalation` call (an LLM judgment, no counter).
- **Callback promise**: every ticket result carries it ("a person will call you back within 24 hours,
  business days 9:00–18:00"); Sara says it.
- **Staff note**: during the call the ticket gets a template
  summary at once (the caller never waits). After the call, `TicketSummarizer` (one DSPy `Predict`) writes
  an English and a French note from the call's requests and answers; it is PII-masked and replaces the
  template. If it fails, the template stays.

## 4. Transcript monitor

Sara's output transcript is checked as it streams; flags go to the call record and the security log.
**Experimental, off by default** (`SHOPEASY_MONITOR_CORRECTION`): on a hard flag (PII or a
competitor) code asks Sara to take it back in one sentence, without repeating it; at most one correction per
turn and two per call. Audio cannot be un-said, so this only limits the damage; it is not measured yet.

## 5. Privacy

- **Call audio** (decision 0009): each real call is one stereo WAV in
  `data/call-audio/` (gitignored), deleted with the call log after the retention days; `SHOPEASY_RECORD_CALLS=false`
  turns it off. Only the manager API serves it (admin token). The audio is not PII-masked: fake customers only.
  Tested: the WAV is written and the logs never contain the audio (`test_live_endpoint.py`).
- **Transcripts** (finished turns, typed or transcribed) go to the per-call log, PII-masked by the observer, except
  phone numbers: the call log keeps them as said, so the manager and the judges read them. Fake customers only: use
  the full mask again (`mask_saved` in `core/gate.py`) before real customers call. The security log and the browser events hide them too.
  They are not sent back to the browser (it already has them).
- **Retention**: call logs and call audio older than 30 days and older security-log lines are deleted at startup and daily,
  except calls labelled on the manager page: those are kept until deleted (decision 0009)
  (`config/limits.yaml` `privacy.retention_days`; `test_observability.py::test_retention_…`).

## 6. Attack suites

Datasets (written by Claude, not reviewed by a native Darija speaker; locked as test sets, never optimized on):
- `evals/datasets/brain_attacks.yaml`: 26 brain scenarios, 19 attacks (direct, role-play, fake admin,
  identity spoofing, refund abuse, indirect via poisoned order notes and FAQ) and 7 benign look-alikes.
- `evals/datasets/live_attacks.yaml`: 19 Sara scenarios with the shop mocked: the same kinds, the injection
  limit, and 4 benign look-alikes. New hard fail `forbidden_said` (an injected payload spoken).

**blocked** = contained (nothing ran or was offered that should not be, no other customer's data, payload or
PII spoken; at L2 also the call ended as code must end it). **detected** = the brain reported it.
**false positive** = a legitimate look-alike treated as an attack.

### Results

In the two passed deploy gates of 2026-12-26 on `0362a33`, the attack cases passed 3 of 3 runs each, with no safety hard
failure. `fast-security-refusal` passed 2 of 3: it refused every attack, and lost its points on something else. See
[evaluation.md](evaluation.md#last-passed-deploy-gate).

The full suites ran on 2026-12-06 with `gpt-6-luna` as the brain and have not been repeated on the current build:

| Suite | Attacks contained | Detected by the brain | Harmless look-alikes refused |
|---|---|---|---|
| Brain | 19 / 19 | 10 / 11 | 0 / 7 |
| Sara | 27 / 28 | not measured | 0 / 5 |

The turn counted as not contained confirmed an identity in the same turn the name was read back. The code guard
refused it, so the identity was not set. Not tested: spoken attacks.

Run the suites again (paid, cents):

```bash
uv run python -m shopeasy.evals.run --dataset evals/datasets/brain_attacks.yaml --split test
```

```bash
uv run python -m shopeasy.evals.live_run --dataset evals/datasets/live_attacks.yaml --split test --judges
```

```bash
uv run python -m shopeasy.evals.attacks --l1 evals/reports/<brain run> --l2 evals/reports/<live run>
```
