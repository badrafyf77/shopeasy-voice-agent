# 0007: Brain reasoning effort `low`

- Status: **accepted** (Phase 8, task 8.4, 2026-12-06)
- Context: the brain is the largest latency term. An orders question takes 3–5 sequential LLM calls (supervisor,
  then a specialist's ReAct turns) at about 1.6 s each with `gpt-6-luna` at its default reasoning effort, so the
  answer starts about 7 s after the caller stops (target: 3.5 s p50). L3 measures Sara with a fixture brain, so
  the brain's share comes from L1.

## Comparison (L1 val + test, 30 scenarios, judges on, same code)

| Reasoning effort | Run | Score | Hard fails | Darija | French | English | Latency p50 / p95 (s) | Cost |
|---|---|---|---|---|---|---|---|---|
| default | `20261206-142634` | 0.931 | 0 | 0.958 | 0.894 | 0.926 | 5.36 / 8.48 | $0.059 |
| default | `20261206-144825` | 0.958 | 0 | 0.958 | 0.988 | 0.917 | 4.72 / 9.79 | $0.065 |
| **low** | `20261206-144806` | **0.986** | 0 | 0.993 | 0.994 | 0.957 | **4.28** / 9.41 | $0.065 |

The two default runs differ by 0.03 at the same code: that is the run-to-run noise. Low is at least as good and
0.4–1.1 s faster at p50; p95 is unchanged (long tails come from the number of calls, not their length).

## Decision
`SHOPEASY_BRAIN_REASONING=low` (the default in settings and `.env.example`; empty = the model's default).
Phase 9 optimizes the brain with this setting. The remaining gap to the 3.5 s target is the number of sequential
calls; see `docs/evals/l3-audio.md`.
