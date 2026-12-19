# ShopEasy evaluation system v2: built the way the book teaches

Status: **agreed 2026-12-07.** It is built in Phases 11–20 of `docs/PLAN.md`, in number order.
Source: Shankar & Husain, *Evals for AI Engineers*, re-read in full on 2026-12-07 (all 12 chapters, the preface, the
diagrams). Chapter notes are in `notes/`, and the checklist of every principle is in `PRINCIPLES.md`. Each rule below
names the chapter it comes from. "(adapted)" marks places where the book's rule had to be adjusted to ShopEasy, such
as our low call volume. Appendix A checks that every checklist row has a place in this design.

---

## 1. What changes

v1.0 organized evals by **where a test runs**: L0 pytest, L1 brain (text), L2 Live (typed), L3 Live (audio) and L4
monitor. A release gate compared **averages** with the last release.

The book never organizes evals that way. It organizes them by **how the system fails**. The failure taxonomy is "the
most important output" of the work (ch3), and everything else hangs off that list:

```
                 real calls + synthetic calls  =  traces
                               │
     ANALYZE   you read them → your notes → failure taxonomy            (ch3, ch4)
                               │
     MEASURE   one evaluator per failure mode                           (ch5–ch8)
               code first; judges validated on your labels
                               │
      ┌────────────────┬───────┴────────┬────────────────────┐
      CI               MONITORING       GUARDRAILS            IMPROVEMENT
      golden set,      every real       only fast code        the metric for
      before ship      call, after      checks, inside        fixes, Phase 19 GEPA,
      (known fails)    it ends          the live call         model upgrades       (ch1, ch9, ch12)
      └────────────────┴───────┬────────┴────────────────────┘
                               │
     IMPROVE   spec fixes → architecture → few-shot → GEPA last         (ch12)
                               │
               back to ANALYZE with new calls  (the flywheel, ch9 Fig 9-2)
```

An evaluator is written **once** and reused in four places: monitoring, guardrails, improvement and model migration
(ch1). In v1, each level carried its own copy of each metric.

| v1.0 | v2, following the book | Book |
|---|---|---|
| Levels L0–L3, one per medium | **Runners**: brain-text, Live-typed, Live-audio and real call. A runner only *makes a trace*. The medium becomes a column you slice results by, not a level | ch1, ch11 |
| A score is an average of parts per turn | **One Pass/Fail per failure mode per call**, counted into a failure rate | ch3, ch5 |
| Release gate: each level × language average ≥ last passed − 0.03 | **Deploy gate** (the book keeps the word, Fig 9-1): every golden case must still pass, **and** for each judged failure mode the *low end* of the range must clear its threshold | ch5, ch9 |
| A judge is trusted at ≥ 80% agreement on 40 labels | A judge is validated by **TPR and TNR > 90%** on a held-out test split. Its rates are corrected (Rogan–Gladen) and reported with a 95% range | ch5 |
| Claude wrote 80 of the 95 labels | **Only your labels are ground truth.** Claude's labels become drafts | ch3, ch4 |
| Monitoring = transcript-monitor flags and a weekly flagged-only review | **Every real call** is scored after it ends. A dashboard shows ranges and raises alerts. The review queue includes **random** calls | ch9, ch10 |
| The failure log mixes agent failures with eval bugs | The taxonomy holds only the ways ShopEasy fails a caller. Eval bugs go in their own list | ch3 |
| Every turn is scored | **The call first** (did the caller get what they needed?). Turns are checked only to find where a failed call broke | ch6 |

The only "levels" the book has are the multi-turn drill-down: **session → turn → coherence** (ch6, Fig 6-1). That is
the only meaning "level" keeps in v2.

**What we reuse:** v1 code stays as *tools*: the scenario planner, simulator, runners, code metrics, attack suites,
output gate and monitor. A v1 metric becomes a v2 evaluator only if its failure mode shows up in your taxonomy. The
v1 datasets become raw material: we run them to make traces for you to read. The attack suites move into the golden
set, because attacks belong in CI (ch8).

## 2. The seven rules everything follows (preface)

| Rule | Where in v2 |
|---|---|
| 1. Define what good output means for your use case | §5: rubrics and the session-success definition |
| 2. Break quality into specific dimensions you can observe | §4: one binary label per failure mode |
| 3. Build datasets that match real use | §4 step 1: real calls from you and friends come first |
| 4. Analyze errors before you change the system | §4 comes before §6 and §11 |
| 5. Measure each change against a baseline | §7 deploy gate; §11 one change at a time |
| 6. Combine automated checks with human judgment | §6: judges checked against your labels; §9: you review calls |
| 7. Close the loop from evaluation back to improvement | §12: the weekly loop |

## 3. The trace: one record per call (ch3, ch8, ch9)

Everything is evaluated on a whole **trace**, never on one step alone (ch3). Today a call is scattered across three
places:
- the call log JSONL holds `transcript`, `brain_step`, `tool_call`, `gate_flag`, `injection` and `handoff`;
- MLflow holds the brain's steps;
- the audio of a real call is not kept at all.

v2 joins them into **one trace per call**, containing:

- **Who and how:** demo customer, runner (real / brain-text / Live-typed / Live-audio), language(s), and caller type
  (you, a friend or the simulator).
- **Sara:** every turn's text, plus **the audio** of real calls if you agree (§14 Q1) and the interruptions.
- **The brain:**
  - Sara's question, the supervisor's route and the specialist;
  - each tool call with its name, arguments and result or error;
  - the FAQ/product ids retrieved and their rank;
  - the answer and the gate result.
- **Guardrails:** each trip and the action taken.
- **Versions:** a hash of Sara's instruction, a hash of the brain program, and the **exact** model ids of the agent
  and the judges (ch2 tip, ch9).
- **Cost and speed:** latency per step, tokens and $ per call (ch10).
- **The caller's verdict:** at the end, "was your problem solved?" (§14 Q3) (ch9).
- **Evaluator outputs,** added after the call (ch9).

**Pipeline states.** Each trace is read along these states. They are used to blame the *first* thing that broke and to
draw the failure heatmap (ch8):

`Hear` → `Delegate` → `Route` → `Select` → `Args` → `Exec` → `Retrieve` → `Answer` → `Gate` → `Relay` → `Speak` → `Act`

| State | What happens there |
|---|---|
| `Hear` | Live turns the caller's speech into text |
| `Delegate` | Sara asks the brain, or does not |
| `Route` | the supervisor picks a specialist |
| `Select`, `Args`, `Exec` | the specialist picks a tool, fills its arguments, and the tool runs |
| `Retrieve` | FAQ/product search |
| `Answer` | the brain's answer to Sara |
| `Gate` | the output gate |
| `Relay` | Sara says what the brain answered |
| `Speak` | the audio matches the transcript |
| `Act` | confirmation, then a write tool |

`Hear` is our "input processing" state. The book's example is PDF or OCR text; for us it is speech recognition (ch8).
An ASR mistake is labeled `Hear`, so Sara and the brain are not blamed for words they never received.

## 4. Analyze: find out how ShopEasy fails (ch3)

### Step 0: fix what is not a measurement problem

The book says to fix ambiguity first and measure generalization after (ch5). Before writing any evaluator, skim the 10
worst traces and ask: "did the prompt say what I wanted?" (ch12). The 6 demo notes, sorted by gulf (ch1):

| Note | Kind of failure | Fix | Evaluator? |
|---|---|---|---|
| #1 no date, no ticket offered for a late order | specification: the agent has no date and no rule for proactive help (ch8: agency) | give today's date; write "ETA passed → offer a ticket" | no; one golden case once fixed |
| #2 a caller line shown twice | application (the event pipeline), not the agent (ch1) | find and fix it; check the role/turn order first (ch2) | a code test on transcript order |
| #3 Darija sounds unnatural | not known yet | needs your examples and the §5 rubric first | decided in §4–§5 |
| #4 speech missing from the text | application (Live's output transcript) | investigate; if Live can drop text, the trace keeps the audio | a code check, if it can be measured |
| #5 "I'll ask the shop" | specification (the instruction and the tool name) | reword it, together with #6 | no |
| #6 rename `ask_shop` → ask brain | refactor | rename across code, datasets and docs | — |

At the same step, write down two rules the book wants decided before evaluating:
- **ambiguity:** when Sara asks and when she infers (ch2);
- **autonomy:** how much initiative Sara takes. Today she confirms before any action; note #1 shows she also needs a
  rule for offering help unasked (ch2, ch8).

### Step 1: collect traces (ch3, ch6)

- **Real calls first.** The book prefers production traces (ch3).
  - You and 2–3 Moroccan friends make 10–15 calls each, with the fake demo customers: 40–60 real calls. The book's
    rule is a few people doing 10–15 tasks each (ch6).
  - Give each friend goals, not scripts. Their failures choose the dimensions (ch3).
- **Synthetic calls fill the gaps,** the book's way (ch3):
  - define the dimensions;
  - you write about 20 combinations ("tuples") by hand;
  - an LLM writes the caller's lines from them;
  - filter hard and throw out anything unrealistic.
- **Dimensions** where we expect failures:
  - language and code-switching;
  - intent;
  - caller style: terse, angry, confused, changes their mind;
  - call length: 2–4, 5–9 and 10+ turns (ch6);
  - noise;
  - difficulty: missing information, a wrong order number.
- **Runner per case.** A brain-only question runs as text; a voice question runs as audio.
- **Simulator check.** The simulator is checked against the friends' calls, because simulated callers are more
  cooperative and shorter than real ones (ch6).
- **Predictions first.** Before running the synthetic set, write one line per case: what you expect and where it will
  fail (ch3).
- **How many.** Target about 100 traces. The real stopping signal is saturation: new traces stop showing new kinds of
  failure (ch3).

### Step 2: open coding, by you only (ch3, ch4)

You do this in the review page (§9). For each call:
- mark it **acceptable yes/no**;
- write a short note on the **first** thing that went wrong (the most upstream one), from the caller's side. Write it
  so someone else can understand it without the trace.

Useful questions while reading:
- Did Sara take the right initiative or the right caution?
- Did the brain loop, or give up early (ch8)?
- Were general "lenses" such as hallucination or a contradicted policy present? Lenses help you see, but they are not
  categories (ch3).

Claude never writes open codes, because this step needs your judgment and taste (ch3). Keep going until you have **at
least 20 failing calls** and new kinds stop appearing (ch3).

### Step 3: axial coding (ch3)

- Claude groups **your** notes into candidate failure modes. The prompt follows the book's: "do not invent new failure
  types".
- You rename, merge and split them **by root cause**.
- Each mode gets a one-line definition, its gulf (specification or generalization), its pipeline state (§3) and
  example calls.
- Eval bugs (a wrong gold answer, a metric bug, a judge-design bug) go to a separate list.
- No mode comes from an LLM's head (ch3 warning).

### Step 4: count (ch3)

- Go back over every trace and mark **1/0 for each failure mode**. That gives a prevalence table, sliced by language,
  runner, call length, intent and caller type.
- To measure a fix later, label **every** instance of that mode in the affected calls, not just the first failure
  (ch3 sidebar).

### Step 5: round 2 (ch3, Fig 3-2)

- Make new calls, open-code them, refine the taxonomy and recode.
- Stop when **no new modes appear and recoding changes nothing**.
- The phase ends with three things:
  - the taxonomy;
  - about 100 labeled traces;
  - the first prevalence table.
- Over time it grows to about 100 Pass/Fail examples **per failure mode** (Fig 3-2).

Specification failures found in this phase are fixed right away and get **no evaluator** (ch5). Only generalization
failures go on to §6. Don't freeze the taxonomy: it changes as you see more calls (ch3).

## 5. Agree on what "good" means (ch4)

- **You are the "benevolent dictator"** (ch4): your labels are the ground truth.
  - Because you are also the developer, the book asks you to check yourself against real users (ch4 note). Your
    friends' "was it solved?" answers and their comments are that check.
  - Labels from people or LLMs with no context on the app are never used (ch5 fn14).
- **One rubric per failure mode,** in `evals/rubrics/<mode>.md`:
  - a definition;
  - Pass and Fail examples;
  - decision rules;
  - a changelog that gives the reason for every change.

  Escalation rulings go into the rubric, and a majority vote never fixes a rubric (ch4). The same file feeds the
  judge's prompt (§6).
- **Session success comes first** (ch6). One rubric answers "did the call achieve the caller's goal?" For example:
  - the right answer, the right action done, or the right handoff;
  - no wrong fact;
  - no action without a yes.

  Write it before any turn-level rubric.
- **Darija needs a second person.** Naturalness and language mirroring are subjective, so one annotator is not enough
  (ch4). **Changed 2026-12-09 (decision 0013):** there is no second person, so "the friend" below is you, a week
  later.
  1. A Moroccan friend and you label the same 20–50 items, including borderline ones. You work **separately, with no
     talking and no LLM help**, because two people using the same LLM agree for the wrong reason (ch4,
     "synthetic-annotator collusion").
  2. Claude computes Cohen's κ per criterion and prepares a sheet of the disagreements. Claude moderates but does not
     label.
  3. You discuss about 5 minutes per disagreement, then change the **rubric**, not the past labels.
  4. Repeat until **κ ≥ 0.6**, or **≥ 0.7** if the labels will feed GEPA (ch4).
  5. Then you label the rest alone (ch5 fn8).

  If κ stays low, split the criterion, for example "French words mixed in" vs "sounds like a Moroccan agent" (ch4).
  Human κ is also a **ceiling**: no judge can be trusted beyond how well the two of you agree (ch4).
- **Anchor set.** You relabel the same 10–15 calls every month, to catch your own standards drifting (ch4).

## 6. Measure: one evaluator per failure mode (ch5–ch8)

### Which evaluator (ch5)

For each **generalization** failure mode, in this order:
1. A **code check**, if the rule is objective. Examples:
   - a regex, a schema or an exact field;
   - running the tool call;
   - "is the price Sara spoke equal to the tool's result?"
2. Otherwise, an **LLM judge** with one criterion only.

Where possible, a mode gets two checks (ch5):
- a **reference-based** one, for golden cases that have a known right answer;
- a **reference-free** one, for real calls that have no answer key.

### The call first, the stages only to diagnose (ch6, ch8)

- The session-success evaluator runs on **every** call.
- Stage evaluators (one per §3 state) find *where* a failed call broke. Code checks are free, so they run everywhere.
  Judges run only where they are needed (ch6).
- **Tool calls are checked in 4 stages:** selection, arguments, execution (including silent empty results) and handling
  the output.
- **Each agent is checked separately,** like Uber's QueryGPT (ch8): Sara's decision to delegate, the supervisor's
  route, the specialist's tool, the answer, the gate and Sara's relay.
- **Write tools** are checked harder than read tools (ch8).
- An evaluator never relies on the final outcome alone. A right answer reached by a shaky path fails on the next input,
  so the **order of tools** is checked too, for example identity before any account tool (ch8).

### Building a judge (ch5)

- **The prompt:** one criterion; Pass/Fail definitions from the rubric; few-shot examples from **your train labels
  only**; output as JSON `{reasoning, answer}`.
- **The model:** a different family from the agent where possible, to avoid self-enhancement bias. Pin the exact
  version (ch5, ch9).
- **The splits:** your labeled calls for the mode go train 10–20%, dev 40–45% and test 40–45%.
  - Dev and test each need **30–50 Pass and 30–50 Fail** (ch5).
  - Real failures are rare, so extra Fails come from perturbed and synthetic calls (ch6).
  - Labeling effort goes first to the Passes the judge misses, because raising TPR narrows the range most (ch5).
- **Tuning:** iterate the prompt **by hand** on dev until **TPR and TNR are both above 90%**, then run it **once** on
  test (ch5). Hand iteration also lets you change a label you now disagree with. DSPy optimization of a judge comes
  later, if ever (ch5).
- **If it stalls:** use a stronger model, split the criterion, or add better train examples (ch5).
- **Flip test:** run the judge 3–5 times on the same calls. A label that flips means the rubric is unclear (ch5).
- **New cases:** use a discovered failure for development. Keep related replays and rewrites in one partition. Reserve unseen families for testing.

### Reporting a number (ch5)

- **Judged mode:** observed rate → corrected rate (Rogan–Gladen) → 95% bootstrap range (`judgy`).
- **Code check:** a count with its range.
- **Always per slice** (language, runner, length bucket), never one global average.
- **Decisions use the low end of the range** (ch5 sidebar).

### Checks for our architecture

Each is built only if its failure mode is in the taxonomy.

**Multi-turn (ch6)**
- Report results by length bucket: 2–4, 5–9 and 10+ turns.
- For a failure that seems multi-turn:
  1. Try to reproduce it as a single question. Many are single-turn failures in disguise.
  2. If that fails, cut the call just before the failing turn (an "N−1 prefix") and sample it many times.
  3. Name the cause: anchoring (stuck on an early guess), truncation, or instruction drift. Sara drifting to French
     is a candidate for drift.
- **Perturbation tests** take a passing call and change one thing:
  - the goal changes mid-call;
  - a clear line becomes ambiguous;
  - the caller says "no, that's wrong";
  - the caller switches language;
  - the caller corrects an order number.

  The **brittleness score** is the median number of changes it takes to break a call. Track it across releases.

**Retrieval (ch7)**
- FAQ/product search is evaluated **on its own**: each query has its right FAQ/product ids, scored with hit rate@k,
  Recall@k and MRR.
- Our "chunks" are whole records. The things to tune are the record text (`faq_text`, `product_text`) and k.
- Synthetic questions get hard look-alike records. They are filtered for realism; a 1–5 rating is fine **only** for
  this filtering. They are confirmed on 20–30 real questions from the friends' calls, because synthetic questions copy
  the source's words and are too easy.
- **Generation** is checked for faithfulness (hallucination, omission, misinterpretation) and relevance. Run a
  context-swap test once.
- "Retrieval right, answer wrong" is kept apart from "retrieval wrong, answer right".

**Tools and agents (ch8)**
- Only authorized tools are called (MCP scope).
- Cases where the agent should have called a tool but answered from memory.
- **The transition failure heatmap** over the §3 states: first failing state × last good state. Redraw it every
  round.
- A map of **all** transitions, successes included, to spot rarely used paths that need tests.

**Security (ch8)**
- 20–30 direct injections, indirect injections hidden in data (poisoned fixtures), and privilege escalation.
- These are the v1 suites, re-checked, and they run **inside CI** on every model change.

## 7. CI: the deploy gate (ch9, Fig 9-1)

The book does keep a gate, but it is not v1's. Before a change ships, **two checks must both pass**:

1. **Golden-set tests**, for known failures.
   - Start with 20–50 cases and grow to 100–200 (ch9). Each case is one behavior we must keep: a core feature, a
     past failure we fixed, an edge case or an attack.
   - A case is added only when a failure mode is **confirmed** (§4, §12), never just because data exists.
   - A case is retired when the product changes under it (ch9).
   - Each case has its own Pass/Fail check, against its known right answer.
   - LLM output varies, so each case runs k times, for example 3 (ch9 fn1). Every case needs a majority. Safety cases also need zero hard failures. Missing answers, incomplete runs and listed unsafe actions block across all cases. See the [current gate](../../evals/golden/README.md).
2. **Failure modes on a fixed replay panel.**
   - Compare observed flagged fractions with the thresholds. Code checks use all completed replays.
   - Judged modes require matching qualified calibration or independent verdicts for every replay.
   - Use the panel for release regression decisions. Use a separately sampled set of ordinary calls for service rates.
   - When metrics conflict, priority is safety > correctness > language > latency > length.

Around the gate:
- **Leakage check on every commit.** No golden input may appear in Sara's instruction, the brain's demos or a judge's
  few-shot examples. This is the most common way teams silently break CI (ch9).
- **Pinned model versions** for Sara, the brain and the judges (ch9):
  - a model upgrade is a code change that goes through CI;
  - a maximum model age is set;
  - the upgrade routine: run CI → try removing old workaround instructions → re-run error analysis on a sample.
- **Unexplained shifts.** If numbers move while nothing changed on our side, suspect the provider and re-run on the
  pinned version (ch9).
- **What a pass means.** Passing CI means "we broke nothing we know about", not "quality is good" (ch9).
- **Cost.** Offline judge scoring goes through the **Batch API**, which costs 50% less (ch12). Every paid run gets a
  cost estimate and your yes first.

## 8. Monitoring real calls: the unknown failures (ch9)

- **After each real call ends,** it gets all code evaluators and session success.
  - The book samples 1–5% of traffic for judges because teams have thousands of calls a day. We have a few, so judges
    run on **every** call, after the call and in batch where possible (adapted).
- **5–7 online evaluators,** for the modes that matter most (ch9). Each appears in `/manager` with:
  - a corrected rate over the last N calls, with its range;
  - a threshold;
  - an **alert** when the range crosses the threshold.
- **Product metrics** sit next to them (ch9): resolved, handed off, call length, time to first answer, the caller's
  "was it solved?", and calling back. If callers say "not solved" while the evaluators look fine, something is going
  undetected (ch9).
- **Guardrails** (output gate, PII check, transcript monitor) stay inside the live call only if they are fast and
  deterministic (ch9).
  - Each one's false-positive rate is measured on passing calls and must stay **below 1%**.
  - Each trip is logged and runs one action decided in advance: reject, retry, or fall back.
  - Safety guardrails come first and are never relaxed.
  - There are two layers: between steps (tool arguments, what passes between Sara and the brain) and on the final
    output.
- **Judge drift** (ch9):
  - every few weeks you label fresh calls and TPR/TNR are recomputed;
  - a change of judge model means full revalidation;
  - new failure cases go into all three judge splits (ch5).
- **A daily look:** you read a few calls a day from the review queue (§9) (ch9).

## 9. The review page in `/manager` (ch10)

**Start small.** Launch with the tested review flow, then use MLflow traces and the review page to record
friction during production reviews. Build on what those reviews show (ch10).

**The minimal page,** like the book's "simple custom UI" (ch10):
- one call at a time: audio player, transcript, collapsible brain steps and tool calls, gate flags, versions, latency
  and $;
- **Pass / Fail / Defer** come first; failure tags appear only after Fail, and Fail requires a note;
- you can mark the turn where the call broke;
- hotkeys: N next, P previous, F fail, D defer;
- progress, such as "12 left".

**Also needed:**
- Labels are **editable, with history.** Your idea of "correct" changes as you see more calls; without edits, early
  labels silently corrupt the data (ch10).
- **Filters:** language, runner, caller type, version, failure tag and length bucket.
- **Buttons:** "add to golden set", "add to judge split" and "log eval bug".
- A view of **where you and the judges disagree**.

**Which calls fill the queue** (ch10):
- While calls are few: all real calls.
- Later, a mix:
  - 50% failure-driven: guardrail trips, judge Fails, "not solved" answers, repeated questions, hang-ups;
  - 30% uncertain: a code check and a judge disagree, or a judge flips. This needs at least one rule-based evaluator
    in the pool, because judges with similar prompts all miss the same calls;
  - 20% random: the only unbiased view, and never skipped.
- A scheduled job fills the queue and notifies you. Safety trips alert at once (ch10).

## 10. Analysis across many calls (ch11)

Claude runs a weekly script over the traces, and you read the output.
- **Distributions** (turns, latency, tool calls, tokens, $), **cross-tabs** against session success (by language,
  length, intent, caller type and version), correlations, and **outliers by IQR**. Ask for many charts at once and
  read only the odd ones.
- **Clusters of Sara's replies,** not only of what callers said.
- **A pattern becomes a failure mode only after** you read 20 calls from it and a testable rule holds for 70–80% of
  them.
- **Confounders are checked before any conclusion.** For example, Darija calls may also be longer or harder, so first
  compare within each slice.
- **Claude may find, search, summarize and plot, but never decides why.** Every "why" is only a hypothesis. It is
  tested by changing one thing and comparing the golden set and the measured modes before and after (ch11).
- **Later, with hundreds of calls:** LLM-extracted features and semantic search, each checked first against your labels
  (≥ 90%) (ch11).

## 11. Improve, in this order (ch12, Table 12-1)

1. **Specification fixes.** First the 6 demo notes, then each spec failure in the taxonomy. These are one-line
   instruction or tool-description fixes; tool descriptions are prompts too (ch8).
2. **Architecture:**
   - a clean, structured state passed to the model. DoorDash cut hallucinations by about 90% this way (ch12); our
     equivalent is `CallState`/`ShopAnswer`;
   - splitting a task into steps;
   - retrieval tuning (k, record text).

   The refund reviewer stays: it is the book's "verification call" (ch12).
3. **Few-shot examples** aimed at observed failures, from the **train split only**, never golden cases (ch12). Two or
   three hand-written variants are compared pairwise, side by side (ch2, ch12). An example: two Darija styles, judged
   by you.
4. **Reasoning setup.** Our models are reasoning models, so they get a thinking-effort setting, not "think step by step"
   prompting (ch2, ch12). Test Predict vs ChainOfThought for the refund reviewer and the judges, and the effort levels.
5. **Phase 19 GEPA comes last.** It needs 50+ of your labels and validated evaluators to serve as its metric (Table
   12-1). Its train/val sets stay separate from the golden set and the judge splits. Your review notes become its
   feedback text; the book's DocWrangler turns reviewer notes into prompt changes the same way (ch10).
6. **Cost, only after accuracy meets the thresholds** (ch12):
   - static instructions first and variable data last, so the provider can cache the prompt;
   - the smallest model that works for each step;
   - batch pricing for offline work.

**Every change follows the same path:** one hypothesis → change one thing → golden set and measured modes before and
after → deploy gate → watch monitoring (ch11, ch12).

## 12. The weekly loop after launch (ch9 Fig 9-2, ch12)

```
deploy with tracing → monitoring flags → you review the queue (random calls included)
   → new failure mode?  rubric + 5–10 golden cases + an evaluator
   → fix → deploy gate → ship → watch the rate drop
```

Every few weeks, revalidate the judges. Every month, relabel the anchor set and audit the golden set. The book says even
an informal version of this loop compounds over time (ch12).

## 13. Your time and the data we need (estimates)

| What | How many | Who | Rough time |
|---|---|---|---|
| Real calls | 40–60 | you + 2–3 friends, 10–15 each | 5–10 min each |
| Open coding, 2 rounds | ~100 calls | you | 2–3 min per call → 4–5 h |
| Axial coding + 1/0 relabel | ~100 calls | Claude proposes, you decide | ~3 h |
| Rubrics | one per mode + session success | you; Claude drafts wording | ~2 h |
| Darija agreement | 20–50 shared items per round | you + one friend | 1–2 h each per round |
| Judge labels | ~100–150 per **judged** mode; code-checked modes need none | you | 30–60 s each |
| Golden set | 20–50 cases | Claude drafts from your confirmed failures; you approve | ~2 h |

Paid runs (brain calls on synthetic traces, judge runs) each get a cost estimate and your yes first.

## 14. Decisions only you can make (later; not all now)

- **Q1.** Can we record the audio of friends' calls? It would use fake customers and stay in `data/`, which git ignores.
  Without audio we cannot tell an ASR error (`Hear`) or a missing transcript (`Speak`, demo note #4) from an agent
  error (ch8). **Answered 2026-12-08: yes** (decision 0009).
- **Q2.** Which friend is the second Darija annotator? **Answered 2026-12-09: none.** You label the same items twice,
  at least a week apart (decision 0013).
- **Q3.** How is the caller's "was it solved?" asked: does Sara ask at the end, or is there a thumbs button on the call
  page? **Answered 2026-12-08: a Yes / No button on the call page after hanging up** (decision 0009).
- **Q4.** What threshold does each failure mode get? Decide this after the first prevalence table, not before.
  Drafted by Claude in Phase 16 from that table (`evals/golden/thresholds.yaml`); yours to change.

---

## Appendix A: every checklist row and where it is covered

Row ids are from `PRINCIPLES.md`.

| Design section | Rows covered |
|---|---|
| §1 What changes | A2, A11, B11, B15, D7, F16 |
| §2 Seven rules | P1, P2, P3, P4, P5, P6, P7 |
| §3 The trace | A5, B1, E13, E14, F7, G5 |
| §4 Analyze | A1, A3, A4, A6, A14, B2, B3, B4, B5, B6, B7, B8, B9, B10, B12, B13, B14, B16, D1, E6, E18, H1 |
| §5 Agree on good | C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11, D17, E1, E2 |
| §6 Measure | A7, A8, A9, D2, D3, D4, D5, D6, D8, D10, D13, D14, D15, D16, E3, E4, E5, E7, E8, E9, E10, E11, E12, E15, E16, E17, E19, E20, E21, E22 |
| §7 CI / deploy gate | A10, F1, F2, F3, F4, F5, F6, F13, F17, F20, D9, H9 |
| §8 Monitoring | D11, F8, F9, F10, F11, F14, F18 |
| §9 Review page | G1, G2, G3, G4, G12, G13, G14, G15, F15, F19 |
| §10 Analysis | G7, G8, G9, G10, G11, G16 |
| §11 Improve | A12, G6, H2, H3, H4, H5, H6, H8, H13, H14, H15 |
| §12 Weekly loop | F12, H12 |
| Kept as they are (☑ in v1) | A13, H11 |
| Not planned, with reason | D12 group metrics: no use unless the taxonomy shows repeated identical lines. E23 memory across calls: ShopEasy keeps none. H7 fine-tuning/DPO/distillation: no GPU serving, volume too low. H10 judge cascade: judge volume too low to need it |
