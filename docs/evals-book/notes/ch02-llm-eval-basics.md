# Ch 2 — LLMs and Evaluation Basics (notes)

Source: `docs/evals-book/chapters/ch02.md`. Running example: email summarizer (sender + key requests).

## Components of an agent (increasing complexity, each with its own failure modes)
"Agent" = anything from one LLM call to a tool loop. **Decide the level of autonomy early**: more autonomy = bigger behavior space = harder to evaluate. Choose by task and error cost.

- Messages: `system` / `user` / `assistant` / `tool`. Debug tip: **check user/assistant roles alternate**; mismatched roles are a common bug.
- **Single call**: one prompt in, one response out. Default temperature → nondeterministic: for evals either `temperature=0` or **run several samples and report confidence intervals** (ch5).
- **Conversations**: series of calls replaying history. New design choices: how much history, context length, cross-turn consistency.
- **Retrieval (RAG)**: keyword (BM25: fast, interpretable, misses paraphrases) vs embeddings (meaning match). Output quality now depends on *what is retrieved* and *how the model uses it* (ch7).
- **Tools**: software for precision/data access (math, system-of-record lookups, formatting). Warning: **validate tool inputs; check security before tools that modify data**.
  - **MCP** eval challenges: servers can change schemas between calls (agent breaks silently); **permission scoping** — if a server exposes 50 tools and the agent should use 3, verify it stays inside its authorized set.
- **Agent loops**: model decides each step; **always cap steps + timeouts**.
- **Multi-agent**: evaluate each agent *and their interactions* (right info passed between them, coherent overall result).

## Prompt fundamentals
First-draft template sections: **Role · Objective · Instructions · Context · Reasoning · Output format · Examples · Delimiters**.
- Reasoning: "think step by step" helps older models; **can hurt reasoning models** (o-series, R1) that already think internally.
- Use a **prompt template** with placeholders; fixes go to the exact section (e.g., add "Do not include quoted text" to Instructions, add a field to Output format) instead of piling notes.
- **Tip (important for us)**: store prompts as files/config, version-control them, **tag or hash each version**, and **log the prompt version + model version + input with each trace** so you can tell whether a behavior change came from a prompt edit, a model update, or a data shift.

## Retrieval fundamentals
Start with **keyword/BM25** (interpretable, strong baseline, great with stable vocabulary like support tickets) → embeddings → **hybrid** with reciprocal rank fusion (RRF), now the production default.

## Tools and agents
- Tool specs: OpenAPI-style name + description + JSON schema. Be precise: types, units, scope limits (e.g., "US numbers only"), edge cases.
- ReAct (Thought → Action → Observation); modern tool-calling APIs do it natively.
- **Make the ambiguity policy explicit in the prompt**: "ask to clarify" vs "infer most likely intent and continue". Explicit = more predictable = easier to evaluate.

## Evaluation setups
**Absolute** ("good enough to ship?"):
- *Reference-based*: compare to ground truth. Expensive; penalizes valid alternatives. Use **only when there is genuinely one correct answer** (extracted field, classification, structured record).
- *Reference-free*: check against criteria (format, completeness, factuality / no invented details) with code rules or an LLM judge. Book's main focus.
- Still worth building a **small golden set (50–100 human-labeled examples)**: validates judges, catches regressions on known-good cases, tracks improvement. Error analysis (ch3) produces these as a byproduct.
- Footnote: for long multi-step agents (tool chains, RAG, multi-session), **reference-based eval becomes more important** because judges struggle with complex outputs; curate labeled datasets as the product matures.

**Comparative** ("which is better?"): pairwise (cheap, good for early dev decisions), ranking/leaderboards; **statistically rigorous A/B tests for production changes with user impact** (ch9). Not the first bottleneck.
