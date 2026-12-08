# Ch 6 — Evaluating Multi-Turn Conversations (notes)

Source: `docs/evals-book/chapters/ch06.md`. Fig 6-1 = drill-down: session → turn → coherence. Highly relevant: every ShopEasy call is a multi-turn session.

Terms: *turn* = one user message + agent reply; *session* = full conversation.

**Laban et al. 2025** (200k+ simulated conversations, GPT-4/Llama, 6 tasks): giving the same info dripped over several turns drops accuracy **~39%** on average. Small loss in ability, **big rise in unreliability**: the model makes an early guess after message 1, commits, and fails to revise when new info arrives. When our multi-turn breaks, it's usually *premature commitment*, not a weaker model.

## Three levels (drill-down, not exclusive)
1. **Session level — start here.** Binary: did the whole conversation achieve the user's goal? Broadest signal, least overhead. Tip: **one Pass/Fail per conversation; resist scoring every turn.**
2. **Turn level — diagnostic only**, for sessions already flagged Fail: find the turn where it went off track (relevant? correct? tone?).
3. **Coherence & memory** — properties that only emerge across turns:
   - Forgetting stated preferences/constraints; contradicting earlier responses; losing track of which workflow steps are done.
   - Diagnose cause (different fixes):
     - **Anchoring failure** (most common): committed to an early answer → prompt strategy "before answering, reread all user constraints stated so far".
     - **Context truncation**: earlier turns not visible → architecture (summaries, memory).
     - **Instruction drift**: system prompt still there but obeyed less over time → repeat key instructions periodically.
   - Cross-session memory eval = 4 questions: **storage** (saved?), **retrieval** (right facts for this context, not unrelated ones), **update** (contradiction replaces old fact), **staleness** (expire/reconfirm old facts). Test with set-in-session-1 / change-in-2 / check-in-3.

## Practical strategies
- **Collect traces**: lightweight chat UI, team members each do **10–15 tasks** with different intents/personas → 100+ traces fast; review manually (goal achieved? instructions followed throughout? where did it break?).
- **Isolate failures**: reproduce the failing turn as a **single-turn prompt with all context**. Example 6-1 (literally a shop returns bot: "return window for X1000 is 15 days", should be 30) → if single-turn also fails it's a **retrieval/grounding** issue, not multi-turn. Example 6-2 (forgot "sci-fi") is genuinely multi-turn → **truncate before the failing turn ("N−1 turn" prefixes) and sample the LLM many times** to get retention rate; build a dataset of such prefixes (real or synthetic).
- **Operationalize session success** concretely, write it as a rubric, validate with ch4. Book's support-bot definition: **"issue resolved and user did not contact support again within 48 hours."**
- **User simulators**: second LLM with persona + goal system prompt, loop until `[DONE]` or max turns. Vary persona (budget, knowledge, personality) and goal (lookup, multi-step, complaint, ambiguous); vary **style: terse, verbose, confrontational, changes mind**. AgentInstruct (LLM generates persona-goal pairs, LLM plays user, LLM evaluates). Chatbot Arena real conversations to calibrate realism.
  - ⚠ Simulators are **more consistent and cooperative** than real users (no typos, don't ignore questions, no abrupt topic changes, less frustration), **shorter and more goal-directed** → miss long-tail meandering failures. Use for coverage; **always validate on real traces**.
- **Stratify by conversation length**: buckets **2–4, 5–9, 10+ turns**; report success per bucket; a sharp drop at a length points to truncation/drift.
- **Perturbation testing** on *passing* conversations: change goal mid-conversation; add ambiguity (does it clarify or guess?); contradict the agent ("no, that's wrong" → corrects or doubles down?). Generates failing traces from known-good ones; catches brittleness. Naturalistic (vs adversarial worst-case).
  - **Brittleness score** = per passing trace, number of perturbations needed to make it fail; report the **median**; track across releases.

## Automated multi-turn evaluation
- **Build a session-level judge first** (full conversation → Pass/Fail on goal met): highest leverage.
- Turn-level evaluators only for specific well-defined modes: programmatic **never contradicts an earlier turn**; judge "**each tool call justified by the preceding user message**"; coherence check that **extracts user-stated constraints and verifies the final recommendation respects them**.

## Pitfalls
Length-correlated failures untested (only short conversations) · overinvesting in turn-level evals (expensive, noisy) · confusing single-turn failures for multi-turn (isolate first).

## Workflow
1 define session success rubric → 2 collect traces (prod / manual / simulator) → 3 stratify by length → 4 diagnose anchoring / truncation / drift → 5 isolate single- vs multi-turn → 6 perturbation tests → 7 session-level evaluators first, turn-level only for specific modes.
