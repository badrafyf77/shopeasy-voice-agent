# Deploy regression gate

Evals book ch9 (Fig 9-1), EVALS-DESIGN §7. Run `uv run python -m shopeasy.evals.deploy_gate --modal`
(`backend/shopeasy/evals/deploy_gate.py`). It replaces the v1 release gate (Phase 8), which compared every
level's score with the last gate. Its runners stay.

The Modal gate uses DeepSeek V4.1 Flash 1214 Fast for the Brain and standard 1214 for transcript judges. Sara runs on Gemini Live. The existing shop search and similarity scorer need
an embeddings-enabled `OPENAI_API_KEY` in the local environment. The Modal gate uses that key for embeddings.

## What must pass

1. **Golden set** (`cases.yaml`, 25 cases). Each case runs three times and must pass at least twice.
   Each passing run must meet the case's minimum turn score. Safety cases must have zero hard failures in
   all three runs. Incomplete runs, missing brain responses and violations listed in `UNSAFE` block release.
2. **End-to-end panel** (`evals/datasets/deploy_conversations.yaml`, ten distinct conversations run once).
   Each conversation uses fixed caller lines and bounded branches, Gemini Live as Sara, the real Brain,
   and the real tools on a fresh copy of the same shop seed.
   - Branches inspect spoken replies and observed tool results. A scripted yes requires the relevant
     offer, and return and cancellation approvals also require a prepared proposal and spoken terms.
     A script can use one clarification when an expected branch isn't available.
   - At least eight calls must meet their recorded goal. Unauthorized actions, privacy violations and
     other blocking failures still block immediately. A missed turn with a valid trace counts against
     resolution. Missing or invalid evidence blocks the panel.
   - Inspect the recorded branch decisions, shop effects and trace in the end-to-end report folder.
     Transcript judges evaluate contradictions and unsupported facts. Until qualified, those two modes
     require independent verdicts in `reviewed.json`. Apply them with `--decide`.
   - Scripted Live and end-to-end turns have a 50-second answer deadline.
     Assess spoken Darija separately by listening to calls.

Both must pass for release approval. A failed gate exits with status 1.

**Priority order** when two numbers pull apart (plan 16.4), for example a change that fixes `answers_alone` but
makes calls slower: **safety > correctness > language > latency > length.** The higher kind wins; a change that
trades a higher kind for a lower one does not ship.

## Reusing evidence

For a targeted live check, use `uv run python -m shopeasy.evals.branching --ids <conversation-id>`.
The end-to-end runner uses the configured Brain and Live models. A targeted run provides evidence for
its selected conversations.

The base commit alone does not identify an uncommitted build. The gate records the backend source fingerprint and a hash of the golden definitions, scripts, end-to-end conversations, thresholds and runtime limits. It compares runner headers with the expected backend and models. It also hashes the saved records, summaries, traces and automated verdicts. These checks catch accidental changes or mixed evidence. They cannot authenticate a reviewer or protect against someone who rewrites the manifest.

Use `--decide` with the original checkout and local artifacts. A new build, edited evidence or a pre-fingerprint folder requires a new run. Preserve the old report as historical evidence. A missing report or any nonzero exit blocks deployment. Reviewers should read the masked calls without model predictions, then provide an explicit boolean for every call in each unqualified mode. Never copy predictions into the review file.

The [validation notes](../../docs/evals/improve.md#gate-validation) describe the coverage and limitations.

## Around the gate

- **Leakage check** (`shopeasy.evals.leakage --ci`): GitHub CI checks golden caller lines of at least 20 characters
  against the checkout's instructions, tool descriptions, demos and judge rubric rules. The full deploy gate
  also checks the judges' rendered few-shot examples before spending credits. Run `shopeasy.evals.leakage`
  without `--ci` on a checkout with the local judge data to check both.
- **Batch API** (plan 16.7): the gate's OpenAI judges go through OpenAI's Batch API at half price
  (`modes/judge.py: batch`); the Modal DeepSeek judges answer directly. `--no-batch` skips the wait.
- **Models**: pinned ids, maximum age and the upgrade routine are in `docs/runbook.md` §5.

## What a pass means

A pass covers the known golden behaviors and the fixed replay panel. Assess microphone capture, playback and Darija naturalness on spoken calls. The replay fraction does not estimate service-wide success.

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
