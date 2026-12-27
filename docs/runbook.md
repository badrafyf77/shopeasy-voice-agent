# Runbook

How to debug a bad call, review real calls every week, and ship a change.

## 1. A call went wrong: the debug order

1. **Read the trace.** Everything one call did is in `data/logs/calls/<call_id>.jsonl` (Docker: the
   `backend-data` volume, `/data/logs`): the transcript (masked, except phone numbers), every tool call with its
   status and time, the brain's steps, the guardrail flags, handoffs, fallbacks. Full prompts and raw model output are not
   saved: reproduce the turn (step 2) to see them. Guardrail events are also in `security.jsonl`.
2. **Reproduce it.** The brain in text, with the `request_en` from the `ask_brain` tool call:
   `uv run python -m shopeasy.brain.cli --customer C003 --real` (paid, a fraction of a cent). DSPy's dev cache
   returns the same answer for the same input; change the wording slightly for a fresh sample. Sara's side:
   write the turns as an L2 scenario and run `live_run --ids <id>` (Live free tier), or the clip as L3.
3. **Find the stage.** Walk the call in order and stop at the first wrong output:
   what Live heard (`input_transcript`) → Sara's tool call (`ask_brain` request, phone digits) → the supervisor's
   tool calls → the specialist's MCP calls and results → the merged `BrainAnswer` → the output gate flags →
   what Sara said (`output_transcript`).
4. **Check the regime.** Model and fallback (`SHOPEASY_*_MODEL`; a `fallback` brain step or a `live_fallback`
   event means the other provider answered), reasoning effort (decision 0007), adapter and native tool calls
   (decision 0002), data (`data/shop.db` reseeded?), config (`config/limits.yaml`: VAD, timeouts, limits),
   ADK version (decision 0004).
5. **Turn it into an example, never a prompt rule**. Add the lesson to the
   [failure taxonomy](../evals/taxonomy.md) and the scenario to a train/val dataset
   (never the locked test). Code bugs get a test.

## 2. Weekly review of real calls (L4)

**The manager page** (`/manager`, admin token) is for daily use:

| Tab | What it is for |
|---|---|
| Overview | "Is Sara doing well?" (the after-call judge against the goal of 8 good calls in 10), calls per day, calls sent to a person, how fast she replies, common problems, safety alerts. Click a count of bad calls to open exactly those calls |
| Refunds, Callbacks | decisions waiting for a person |
| Calls | every call with its recording, text, automatic review (what each AI judge decided, and why when it found a problem) and your review (good, bad or skip). **To review today** lists the suggested calls. "Technical details" shows each step with its time |

- **Version menu.** It filters the overview and the calls, and starts on the latest Sara. Refunds, callbacks and safety alerts
  always show every version. A new version starts when Sara's or the brain's instructions, the models or `limits.yaml`
  change and the backend restarts. A code-only fix keeps the same version. The numbers are kept in
  `data/logs/versions.txt`.
- **After-call judges.** They are paid and off by default. With the Modal endpoints set, `SHOPEASY_MONITORING_JUDGES=true` lets
  DeepSeek V4.1 Flash 1214 score session success, unsupported replies and contradictions. Without them the overview says
  "Too early to tell".
- **Suggested calls** are chosen at 09:00 Casablanca time while the backend runs. With 20 unreviewed calls or fewer, all are
  listed. Above that, the list aims for 50% failures, 30% uncertain and 20% random, plus every safety call.

With the backend stopped, score the missing calls and build the weekly report:

```bash
uv run python -m shopeasy.evals.monitoring --judges
```

```bash
uv run python -m shopeasy.evals.weekly_monitoring --days 7
```

Once a week, read `data/reviews/monitoring-<date>.html` next to the suggested calls. Compare within a language and a call
length before you believe a pattern. Then:

1. Review at least 20 calls for a candidate pattern, and confirm a testable rule that holds on 70–80% of them.
2. Add the confirmed failure to the taxonomy, then its rubric, 5–10 reviewed golden cases and its check.
3. Fix one thing at a time, run the deploy gate, and watch the rate afterward.

A judge raises an alert only when it is calibrated for its current model and prompt. After a change to either, run a new exam
on calls it has not seen. See [Judges](evaluation.md#judges).

## 3. Known symptoms

| Symptom | Likely cause | What to do |
|---|---|---|
| Sara greets, then never reacts to speech | no `input_transcript` events: audio not reaching Live, mic blocked | check the browser's mic permission; `live/agent.py` sends audio as `audio=` (a Live model ADK does not know ignores the old field) |
| A short "yes" / "Ah." is ignored | voice detection missed it | known cost of the default; `live.vad.start_sensitivity: high` hears it but garbles first messages ([measurements](evaluation.md#audio)) |
| The caller is cut off while saying a number | end-of-speech too eager | keep `live.vad.end_sensitivity` at the default |
| Darija caller answered in French | known language drift | log the call as an example |
| "Live session failed" in the browser | the Live model is down or over quota | a failure before the call starts switches to `gemini-3.8-live` automatically; otherwise check the key's quota (free tier) |
| A `fallback` brain step | brain provider outage | `FallbackBrain` answered with the fallback model; if both fail, Sara apologizes and offers a person after 2 failures |
| The caller hears that all lines are busy | 4 calls are active | wait, or raise `call.max_active` in `config/limits.yaml` if the brain's provider allows more requests at once |
| A refund says "approved, not paid yet" | the shop could not be reached after the approval | click **Pay now** on the manager page: it finishes the same decision and never pays twice |
| Answers are slow | routing, shop lookup, provider retry or reply audio | run `uv run python -m shopeasy.evals.latency data/logs/calls` and check the stages. The timings are server-side. |
| "Is Sara doing well?" says "Too early to tell" | fewer than 10 calls of this version were judged, or the judges are off | choose "All versions", or set `SHOPEASY_MONITORING_JUDGES=true` |
| Sara reports a technical problem in every call, or the Docker build cannot find `auth.docker.io` | the network's DNS | use another DNS server, such as 1.1.1.1 |
| A `template_leak` flag | the Live model spoke its chat template | log it; frequent = consider the fallback model |
| `docs_unavailable` from `search_docs` | the help-center articles could not be embedded when the shop server started, usually because Gemini's free quota (1,000 embeddings a day, shared with live searches) was used up | restart `mcp-readonly` after the quota resets (decision 0012) |
| A brain answer about warranty, installation, security… is wrong | the docs or the retrieval | `search_docs` results are in the trace (`Retrieve` steps); check the section, then `evals/datasets/docs_scenarios.yaml` |

## 4. Shipping a change

Run the full [deploy gate](evaluation.md#what-the-gate-requires) before shipping changes to Sara, her tools, the brain, judges or runtime limits.

```bash
uv run python -m shopeasy.evals.deploy_gate --modal
```

It costs about $0.17 and takes about 13 minutes. If a judge flags a call, read it, write `second_look.json` in the run's folder,
then decide again for free:

```bash
uv run python -m shopeasy.evals.deploy_gate --decide evals/reports/deploy-<time>
```

The gate refuses to run a build that already failed on something Sara did: fix it first. After a pass, update the last gate and
the history in [evaluation.md](evaluation.md), and add the run's report with `git add -f`. Keep the whole run folder: a
decision needs its traces. GitHub CI only runs the free checks and the browser tests.

## 5. Letting someone call from another place

`scripts/remote-calls.sh` starts the whole app and opens two temporary Cloudflare links (it needs
`brew install cloudflared`, no account). Ports 8000 to 8002 and 8080 must be free.

1. Reset the shop so every demo situation exists: `uv run python -m shopeasy.shop.seed --reset`. This wipes the
   shop's proposals, tickets and refunds. Traces, audio and labels stay.
2. Run the script and send the `/call` link it prints. Tell callers that calls are recorded and that they must
   play a made-up customer, never their own name, phone number or address.
3. Press Ctrl-C when they finish. While it runs, anyone with the link can call Sara on your API keys. The
   manager page stays behind the admin token.

## 6. Models: pinned ids and upgrades

The models in use are listed in [ARCHITECTURE.md](ARCHITECTURE.md#7-models). The ids are settings (`.env.example`).

- **Pinned.** A model id changes only in a commit, and that commit goes through the deploy gate. Where a provider
  serves dated snapshots, pin the dated id. Each trace header records the versions that answered, and each judge
  run records the model the provider says it served (`served`).
- **Maximum age: 12 months**. Older than that, plan an upgrade: providers retire
  models and old ones fall behind.
- **Upgrade routine**: change the id → run the deploy gate → try removing workaround instructions written
  for the old model (specification fixes stay) and run the gate again → read 10 new calls or replays and look for
  new failure modes → only then ship. A change to a judge's model, rubric or reasoning effort needs a new
  exam on calls it has not seen ([Judges](evaluation.md#judges)).
- **"Nothing changed on our side?"** If rates move with no commit: run the gate again on the same commit, compare
  the `served` model ids and the trace versions with the last gate's, and check the provider's status page. A
  different served id, or the same id with different numbers, points at the provider: note it in the taxonomy.
