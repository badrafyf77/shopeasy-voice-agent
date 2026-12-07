# Ch 12 — Improving LLM Agents (notes)

Source: `docs/evals-book/chapters/ch12.md`. Figures: 12-1 KV cache prefix reuse; 12-2 model cascade; 12-3 logprobs → confidence. The "Improve" step: accuracy first, then cost; every change verified with evaluators + CI.

## Accuracy — low effort: prompt refinement
- **Fix specification errors first** (before building evaluators). "Homes" undefined → add "default to single-family houses unless they say condos/townhomes".
- Tip: **before writing any evaluator, skim your 10 worst traces and ask "did the prompt actually say what I wanted?"** — about half of early failures vanish with a one-line edit.
- 2–3 few-shot examples targeting observed failures, **distinct from CI test cases** (else inflated scores). Large library → **dynamic few-shot by embedding similarity** (≈ DSPy KNNFewShot).
- Role/persona guidance; CoT for non-reasoning models only; for reasoning models tune the **thinking budget** instead.
- Validate with the golden set.

## Accuracy — medium effort: change how the agent works
- **Decompose** into focused, separately evaluable steps (extract constraints → query → filter/summarize → answer).
- **Tune RAG retrieval** (query rewriting, chunking, k, light rerank): retrieval often drives quality more than generation.
- **DoorDash support chatbot**: hallucinated refund policies / misread order details because raw delivery history (every event, ping, chat, status) was dumped in the prompt → **add a layer that summarizes relevant history into a clean structured form** → tested with **thousands of LLM-simulated dasher conversations**, measured hallucination rate → **~90% fewer hallucinations**, held in production. No model change. (Very close to our CallState + ShopAnswer design.)
- **Rewrite tool descriptions** for argument errors: `date: string in YYYY-MM-DD format (e.g., "2025-03-10")`.
- **Self-consistency** (sample N at temp>0, majority vote) for high-stakes judgments; costs N calls.
- **Verification call**: a second LLM checks the first ("does this email reflect the listing data? match the persona?") — for important outputs only (latency/cost).
- **Synchronous guardrails** (regex, parsers) to prevent embarrassing failures.

## Accuracy — high effort: model-level
- Fine-tuning with **PEFT (LoRA/QLoRA)**: single GPU, hours; **50–200 good examples** often enough for a narrow task. Preference tuning: **DPO** (pairs), **KTO** (single desirable/undesirable labels) for style/quality issues. Needs serving infra (vLLM/TGI or Together/Fireworks/Modal); economics must work.
- Human review UI feeding fine-tuning data + revealing missed failures.
- **Automated prompt optimization** (DSPy, TextGrad, OPRO): prompt as a tunable artifact, metric from ch5 as objective; needs a **well-defined eval function + enough labeled examples** (Table 12-1: **50+**). fn1: **try only after exhausting quicker methods** (harder to debug/maintain).

## Cost (only once accuracy meets requirements; verify quality stays)
- **Match model size to task**: small model for classification/extraction/intent; big for complex reasoning.
- **Cut tokens**: concise instructions; tune # retrieved docs; summarize a long doc once with a cheap model; ask for concise/compact output (YAML over JSON/prose for structured output).
- **Cache-friendly prompts**: provider prefix caching (Anthropic: cache hits 10% price, up to 85% lower latency on long prompts) only on **byte-identical prefixes** → **static instructions first, variable data last**; even whitespace breaks it; keep formatting stable.
- **Batching** for non-time-sensitive work (OpenAI Batch API: 50% off, 24 h window) → **offline evaluators on a day of production traces, CI scoring**.
- **Distillation**: teacher outputs → fine-tune student; student ≤ teacher, inherits its hallucinations, worse on rare/shifted inputs; compare error profiles; needs serving; only for high volume.
- **Model cascades** (FrugalGPT; task cascades Shankar et al. 2026): proxy (cheap) first → if confidence ≥ threshold accept, else escalate to oracle (best current system). Needs binary verdict + confidence.
  - Confidence: **logprobs** for classification (normalize p(true), p(false) from top logprobs) — best case; **verbalized confidence** (structured `{answer, confidence 0–10}`) for open-ended — use with caution (RLHF models overconfident).
  - Sidebar: don't trust confidence at face value; check correlation of proxy confidence with proxy==oracle agreement on held-out data. Poor calibration → no threshold found → everything goes to oracle (safe default).
  - **Offline calibration**: run proxy + oracle on N held-out; mark matches; sort by proxy confidence desc; threshold t = lowest confidence where cumulative match rate ≥ target r (e.g., 0.95).
  - Escalated queries are slower (two models); fine when 70–80% are handled by the proxy. Can chain >2 models.
  - Example use: **cascade the production LLM judge** ($0.02/trace × 10k/day).
- **Routing**: classifier picks the model up front (no latency penalty, but misroutes get no second chance). Combine: router for obvious cases + cascade for the ambiguous middle. RouteLLM (85% cost cut, 95% GPT-4 quality), Microsoft Foundry Model Router, Martian.

## Lifecycle continues
Every improvement changes the failure distribution (a fix can create a new failure; a cheaper route can degrade subtly) → keep looping. Datasets go stale; taxonomies need revisiting; new evaluators for new modes; improvements go through CI. **Even an informal weekly loop (review some traces, update the golden set, fix the worst prompt) compounds.**

## Table 12-1 — choosing a strategy (start at the top, work down)
| Strategy | Effort | Data | Best for |
|---|---|---|---|
| Prompt refinement | Low | a few failing examples | spec failures, formatting, missing constraints |
| Architecture (decomposition, retrieval, tools) | Medium | understanding of failure patterns | multi-step errors, missing info, complex workflows |
| **Automated prompt optimization (DSPy, TextGrad)** | Medium | **50+ labeled examples + evaluation function** | systematic gains when manual iteration plateaus |
| PEFT (LoRA/QLoRA) | High | 50–200+ | narrow tasks prompting can't fix |
| Full FT / DPO | High | 500+ examples or pairs | style/tone/format across many tasks |
| Distillation + cascade | High | large labeled set + oracle | cost at high volume |

## Next steps (open areas)
Evaluating reasoning traces; **multi-agent** (inter-agent communication, collective behavior); process reward models (per-step scoring); long-running autonomous agents blur evaluation and monitoring.
