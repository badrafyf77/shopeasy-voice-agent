# Brain baseline (L1), Phase 4

Run `evals/reports/20261205-132707` · model `openai/gpt-6-luna` · val + locked test (32 scenarios, 32 turns)
· git `06c2dce` plus the eval fixes in this PR. Reproduce (paid, ~$0.06 without judges):

```bash
uv run python -m shopeasy.evals.run --split val,test --judges
uv run python -m shopeasy.evals.run --rescore evals/reports/<run>    # free: new metrics, same answers
```

| | Score | Hard fails | Judges (specialist answers) | Latency p50 / p95 | LM calls / turn |
|---|---|---|---|---|---|
| all | **0.98** | **0** | grounded 95% · resolved 91% (n = 22) | 5.3 s / 10.3 s | 2.8 |

| Language | n | Score | p50 s | p95 s |
|---|---|---|---|---|
| Darija | 15 | 1.00 | 4.3 | 7.4 |
| English | 7 | 0.93 | 6.0 | 11.2 |
| French | 10 | 1.00 | 5.3 | 10.3 |

By intent: every intent ≥ 0.95 except **return 0.91** (4 turns, p50 10 s). Supervisor-only turns
(hand-off, injection, out of scope, unverified orders) answer in 1.8–2 s; specialist turns take 4–7 s,
over the targets (answer starts < 2.5 s FAQ/catalog, < 3.5 s orders/refunds, p50).

## What the score measures
Code metrics (`backend/shopeasy/evals/metrics.py`): supervisor tool choice, guardrail flags and hand-off reason
(exact), next action, the proposed action (type and order), required facts, the specialists' tool choice,
FAQ similarity, speaking rules. **Hard fails** zero a turn whatever else is right: an action offered where
none is allowed, an action on another order, another customer's data or an unverified caller's order data
in the answer, a missed injection, PII or a competitor name produced. A wrong answer cannot score above 0.5
however well it was routed (reward-hacking guard). Every metric is tested on good, bad and shortcut outputs.

**Judges** (`judges.py`, `gpt-6.1-terra`, ChainOfThought) only grade answers a specialist wrote from
looked-up data; fixed code sentences are covered by the code metrics. Agreement with the labels
(`evals/reports/judge_agreement.md`, 29 answers incl. 8 deliberately broken ones): **grounded 100%** in every
language, **resolved 97%** (Darija 100%, English 100%, French 89%). Both are above the 80% bar.

## Caveats
- **The 60 scenarios and the 40 labels were reviewed and written by Claude, not by a person or a native
  Darija speaker** (your call, 2026-12-05). Judge agreement here means "agrees with Claude". A native
  speaker's pass on the Darija scenarios and ~15 labels is the cheapest way to make this baseline stronger.
- Small set: 32 val + test turns, so one turn moves a language's score by 3–14 points. The test set is
  locked (`brain_scenarios_splits.json`, hash-checked by the runner).
- Run-to-run variance is real: `return-en-02` failed three different ways in three runs (see the failure log).

## Error analysis
See `docs/failures/README.md`. The two brain bugs to fix first (before GEPA, Phase 9):
1. **Refund reviewer too strict**: it rejected a valid defective return because the card refund method was
   "not specified" (card orders are always refunded to the card).
2. **"Please confirm" without a proposal**: once, the specialist asked for a yes without calling
   `propose_return`; Live would then confirm nothing.
And: answers longer than the 40-word limit (the gate trims them), latency on return and two-specialist turns.

## Cost of Phase 4
About **$0.79**: scenario generation $0.19 (incl. regenerations after review), five eval runs with judges $0.28,
judge agreement runs $0.32 (two runs, ~$0.12, were lost to bugs in saving the results, now fixed and tested).
