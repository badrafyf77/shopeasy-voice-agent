# Preface + Ch 1 — Introduction (notes)

Source: `docs/evals-book/chapters/preface01.md`, `docs/evals-book/chapters/ch01.md`. Book: Shreya Shankar & Hamel Husain, *Evals for AI Engineers* (O'Reilly).

## Preface: what lasts vs what moves
Durable principles (the book's spine):
1. Define what good output means for your use case.
2. Break quality into specific, observable dimensions.
3. Build datasets that match real use.
4. **Analyze errors before you change the system.**
5. Measure each change against a baseline.
6. Combine automated checks with human judgment.
7. Close the loop from evaluation back to improvement.

Fast-moving techniques (expect them to change): AI helping find/group errors, sampling traces for humans, writing/validating an LLM judge, agents proposing eval cases, deciding where a human reviews/overrides.

Scope: **application-centric** evaluation only (not MMLU-style benchmarks, not training). Model choice = prototype with your own app + data, then evaluate each model with these techniques.

Structure: Part I Foundations (1–2) · Part II **Analyze** (3 error analysis, 4 collaborative) · Part III **Measure** (5 automated evaluators, 6 multi-turn, 7 RAG, 8 tools/agents) · Part IV **Production & Improve** (9 CI/CD + monitoring, 10 review interfaces, 11 trace data analysis, 12 improving agents).

## Agent vs application
- *Agent* = the LLM-driven part (decides, calls tools, outputs). *Application* = everything around it (UI, DB, API, infra).
- Failures come from either; the book focuses on **agent-level** evaluation.
- Air Canada bereavement chatbot (Moffatt v. Air Canada, Feb 2024): hallucinated refund policy, airline held liable. Lesson: a systematic check on common **policy questions** would have caught it → directly relevant to ShopEasy refund/return policy answers.

## What evaluation is
"The systematic process of understanding and measuring quality in an LLM application": **qualitative** failure-pattern analysis + **quantitative** frequency measurement. Output must be interpretable and actionable. One app needs **many** evaluations (one per quality dimension). Rigor is a spectrum (quick checks → rubrics + systematic sampling).

Four ways evals plug into an app:
- **Monitoring** — continuous background checks for drift/degradation.
- **Guardrails** — evals in the critical path: block, retry, fall back.
- **Improvement mechanisms** — labeled examples, few-shot demos, failure cases that drive architecture changes.
- **Model migration** — compare model versions, decide when to switch.

Prelaunch eval finds failures before users; **production monitoring** finds failures that only appear with real input distribution shift (ch9).

## Lifecycle stages
Pretraining (intrinsic: perplexity, scaling laws) → post-training (SFT, preference/DPO, process reward models, RLVR; benchmarks) → **application** (your job: define success, metrics, monitoring). The post-training method shapes the error types you'll see.

## Three Gulfs (Fig 1-1, from Shankar et al. 2025, after Norman 1988)
| Gulf | Between | Meaning | Fix direction |
|---|---|---|---|
| **Comprehension** | developer ↔ data | you don't know what inputs look like, nor how the system behaves on them at scale (being fooled by a few good examples) | look at more traces before changing anything; characterize inputs and outputs at scale |
| **Specification** | developer ↔ agent | intent only loosely captured in prompt/agent logic; LLM guesses unstated choices | make expectations explicit (prompt / agent logic) |
| **Generalization** | data ↔ agent | prompt is clear but LLM still fails on some inputs; unavoidable | **measure** frequency, then stronger interventions: examples, better retrieval, fine-tuning, or redesign (e.g., take sender from metadata instead of parsing body) |

Customer-support example in the book (exactly our case): Comprehension = multilingual messages, typos, multi-part questions; Specification = defining "good" (bot that apologizes when it should escalate); Generalization = good on billing, bad on rarer product questions.

Key rule: when you find a mistake, ask "is the requirement explicit?" No → **specification failure**, fix the prompt/logic (don't build an evaluator for it). Yes but still fails → **generalization failure**, build an automated evaluator to measure its rate.

Stakes: the less users can catch mistakes themselves (a voice caller can't see the order DB) and the higher the error cost, the more rigor needed. Apps may need to ask clarifying questions to reduce spec gaps (stylist example).

## Analyze → Measure → Improve (Fig 1-2)
- **Analyze**: read traces (full record of what the agent did per request), talk to experts on what "correct" is, list failure modes. Don't quantify yet. Mostly bridges Comprehension, but surfaces all three gulfs.
- **Measure**: quantify the *generalization* failures with evaluators (code rules or LLM judge) so impressions from a few traces don't mislead. E.g., boilerplate-in-summary in 8% of thousands of outputs.
- **Improve**: spec gap → tighten prompt/logic; generalization → examples, retrieval, fine-tuning, redesign. Ch12 orders fixes by effort.
- Each pass sets the right level of rigor; loop forever.
