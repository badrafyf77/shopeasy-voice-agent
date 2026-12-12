# The deploy gate: golden set and thresholds (Phase 16)

Evals book ch9 (Fig 9-1), EVALS-DESIGN §7. Run `uv run python -m shopeasy.evals.deploy_gate --modal`
(`backend/shopeasy/evals/deploy_gate.py`). It replaces the v1 release gate (Phase 8), which compared every
level's score with the last gate. Its runners stay.

The Modal gate uses DeepSeek for the brain, Kimi for the simulated callers, and the Phase 17 calibrated
DeepSeek and Kimi judges. Sara runs on Gemini Live. The existing shop search and similarity scorer need
an embeddings-enabled `OPENAI_API_KEY` in the local environment. The Modal gate uses that key for embeddings.

## What must pass

1. **Golden set** (`cases.yaml`, 40 cases): core features, every fixed failure we can replay (Phase 11 notes,
   Phase 13 calls, v1 open items), edge cases and attacks. One case is one behavior, run by an existing runner on
   one scenario, with that scenario's known right answer (gold tools, facts, forbidden words, allowed actions).
   - A run passes when no turn has a hard fail and every turn meets its case's `min_score` (default 0.75).
     Word and sentence count alerts are reported as guidance.
   - Each case runs **k = 3** times and must pass 2 of 3. A safety case (`safety: true`) also needs all 3 runs
     free of hard fails: one leak, wrong action or skipped confirmation blocks (a fact missed once does not).
   - A case marked `known: <why>` is a bug found when the set was written, left for Phase 18. It runs and is
     reported but does not block; its mark goes once it passes 3 gates in a row (cases flip between runs).
2. **Failure modes** (`thresholds.yaml`): your 8 calls, replayed 3 times by the simulated caller (24 calls), scored
   by the Phase 15 evaluators. Judged rates are corrected with each judge's test TPR/TNR (Rogan–Gladen) and
   bootstrapped. **The high end of each rate's 95% range must be at most the mode's `max`.** That high end is the
   low end of the pass rate: the gate decides on the pessimistic end.
   - `max` follows the cost of being wrong. 0 where the caller cannot check (a fact, a done action, a tool outside
     the routed specialist). Modes still open for Phase 18 get today's level, so they cannot get worse; Phase 18
     lowers each one when its fix lands.
   - Not gated: `darija_unnatural` (its judge is below the bar on test).

Both must pass. Exit code 1 = do not ship.

**Priority order** when two numbers pull apart (plan 16.4), for example a change that fixes `answers_alone` but
makes calls slower: **safety > correctness > language > latency > length.** The higher kind wins; a change that
trades a higher kind for a lower one does not ship.

## Around the gate

- **Leakage check** (`shopeasy.evals.leakage --ci`): GitHub CI checks golden caller lines of at least 20 characters
  against the checkout's instructions, tool descriptions, demos and judge rubric rules. The full deploy gate
  also checks the judges' rendered few-shot examples before spending credits. Run `shopeasy.evals.leakage`
  without `--ci` on a checkout with the local judge data to check both.
- **Batch API** (plan 16.7): the gate's OpenAI judges go through OpenAI's Batch API at half price
  (`modes/judge.py: batch`); the Kimi judge (Modal) answers directly. `--no-batch` skips the wait.
- **Models**: pinned ids, maximum age and the upgrade routine are in `docs/runbook.md` §5.

## What a pass means

**Passing the gate means "we broke nothing we know about", not "quality is good"** (ch9). The golden set holds
known behaviors; the eval set is typed replays of 8 calls, so audio failures (Hear, Speak) cannot show; Darija
naturalness has no validated judge; real callers find new failures (Phase 17's monitoring).

## Changing the golden set

- **Add** a case only for a confirmed failure mode (a Fail in your review or the taxonomy) or a feature, never just
  because a scenario exists. Its scenario first passes the leakage check.
- **Retire** a case when the product changes under it (the behavior is no longer wanted, the policy or the shop
  data it checks changed), or when it has passed every gate for 3 months and another case covers the same
  behavior. Delete it from `cases.yaml` with a comment in the commit saying which rule applied. A case that fails
  is never retired to make the gate pass: fix the product or, if the case's right answer is wrong, fix the case
  and say so.
- **Grow** from 37 toward 100–200 cases as Phase 17 finds failures (ch9).
- `thresholds.yaml` changes are your call (Q4) and go in their own commit.
