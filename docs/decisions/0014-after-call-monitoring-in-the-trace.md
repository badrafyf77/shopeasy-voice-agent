# 0014. Store after-call scores in the call trace

## Decision

Write scores as append-only events after the call footer. Use that footer to calculate call duration.
The worker scores completed real calls only, shares an advisory lock across workers on the same data
volume and retries missing scores. The dashboard and weekly report read the same saved events.

Use DeepSeek V4.1 Flash for session success and Kimi K3.1 Pro for unsupported replies and
contradictions. Record the model ID and prompt fingerprint alongside each score. Correct judge rates
only with matching held-out calibration. Keep review candidates as call references in the local
review ledger until their labels and dataset membership are reviewed.

## Verification

Held-out results on December 11, 2026

| Evaluator | Model | Items | TPR | TNR |
|---|---|---:|---:|---:|
| Session success | DeepSeek V4.1 Flash | 8 | 100% | 100% |
| Unsupported replies | Kimi K3.1 Pro | 20 | 100% | 92% |
| Contradictions | Kimi K3.1 Pro | 23 | 100% | 100% |

The initial real-call backfill covers nine saved calls from December 8–9. V1 qualification uses these
calls, held-out judge results and automated tests. Ongoing real-call reviews and guardrail rates are
tracked in production.
