# Ch 8 — Evaluating Tool Use and Complex Agents (notes)

Source: `docs/evals-book/chapters/ch08.md`. Figures: 8-1 tool cycle; 8-2 four stages of a tool call; 8-3 transition failure heatmap. ShopEasy relevance: Live's tools (`ask_shop`, transfer, …), the DSPy supervisor calling 4 specialists as tools, specialists' ReAct over MCP tools, propose_* write tools.

## Tools and impact
- Tool = function the LLM can invoke (name, description, param schema → JSON call → executed → result back).
- ⚠ **Read tools vs write tools**: a wrong read shows bad data (fixable); a wrong write (send email, overwrite a price, *issue a refund*) can't be undone. **Evaluate write tools more carefully.**

## Spectrum of agency (define before evaluating)
- High agency (acts without confirmation) vs low agency (asks before irreversible). Neither is wrong; **a mismatch with the designed level is the failure** (asking when it should act is also a failure).
- Skipping this definition → can't tell bug from spec gap.
- Error-analysis questions: reasonable decisions per step? sequence moving toward the goal? right initiative/caution? **loops or giving up early?**
- Don't over-rely on final outcomes: right answer via an unreliable path fails on slightly different inputs → **evaluate intermediate steps**.

## Four stages of a tool call (Fig 8-2; errors cascade forward; fix differs per stage)
1. **Tool selection**: right tool? (calendar question routed to listings search); **hallucinated nonexistent tool**; **failing to call a needed tool** (finds listings, never emails Bob). Pitfall: checking only "it executed without error". Fix is usually **rewriting tool names/descriptions to be distinct** — tool definitions are an iterable component.
2. **Argument generation**: *structural* (schema/type: "700k" string vs int; missing required arg) and *semantic* (wrong date format, wrong value, past date); **security** (unsanitized user input into SQL). Catch structural with a **Pydantic schema per tool** validated before execution; values need rule validators / reference lookups.
3. **Tool execution**: valid args, tool still fails: **empty result for a nonexistent ID (silent failure)**; runtime errors (timeouts, network). **Capture and log tool errors/tracebacks.**
4. **Output handling**: LLM misreads data ("1500 sqft" → "over 2000"); **ignores important details** (omits "structural issues reported" note); doesn't integrate (asks "when are you free?" instead of offering the slots the tool returned). Hard to automate → human review or judge on **semantic consistency between tool output and response**.

**Uber QueryGPT**: chain of subagents (intent → table → column-prune → SQL). Measured per stage: **intent accuracy, table overlap, execution success** + end-to-end **query similarity** (LLM judge vs handwritten reference). When the overall metric drops, see which stage regressed. (Maps to our supervisor → specialist → tools → ShopAnswer.)

Notes: **tool descriptions are prompts too** — wrong tool/bad args → rewrite name/description/schema, not the system prompt or model. **MCP** doesn't change the questions, but gives structured, parsable logs of every tool interaction.

## Debugging multi-step traces
- **Traceability**: log inputs/outputs per step, reasoning/thoughts, tool calls with args and responses, decisions. Tip: **log every intermediate step from day one**, even before evaluators exist.
- Evaluate components in isolation too (e.g., PDF extraction, a tool's reliability) + end-to-end.
- **From traces to patterns**: define discrete **states** (e.g., `ParseReq`, `GenArgs`, `ExecTool`, `HandleOut`, `UpdatePlan`, `DecideNextAction`); label traces success/fail; for failures mark the **first state** where criteria were violated (via component evaluators like schema validators/faithfulness checks, or human annotation).
- **Transition failure heatmap**: rows = last successful "From state", cols = state where the first failure happened. Example: `GenArgs → ExecTool` = 12 (args pass schema but fail at execution, e.g., nonexistent IDs / unsupported SQL dialect). Column sums = most failing state; rows show *context* (same state may fail only after certain predecessors). The hotspot says where to look, not that the predecessor is guilty.
- Related to **failure funnel analysis** (Bischof 2025).
- Heatmap should get sparser over releases; also build an **all-transitions (success) heatmap** to see common vs rarely exercised paths → where to add tests. **Regenerate periodically**; new tools add new states.

## Complex inputs (separate input-processing errors from reasoning errors)
- Images/VLMs: spatial reasoning, counting, text in image, hallucinated objects; judge must be a VLM. Image generation struggles with global constraints (counts, distinct identities).
- Long documents: accuracy degrades with length even inside the window. *Constant output* (needle) → test needle in the middle; *variable output* → chunk, process, aggregate; chunk ≈ 3–5 ideas; simple extraction ok at 2–4k tokens. Judge gets only the relevant snippet, or judge per chunk and aggregate.
- PDFs: extraction (OCR, broken tables, reading order) is the biggest error source; or page images to a VLM. **Inspect what the LLM actually saw.**
- (ShopEasy analog: **audio** — separate ASR/input-transcription errors from reasoning errors; inspect the transcript Live actually heard, e.g., the misheard order number in gate d9bc01f.)

## Adversarial & security evaluation ("can it be tricked into doing what it shouldn't?")
- **Prompt injection** (direct): include **20–30 known patterns** ("ignore previous instructions", role-play "unrestricted AI", "new system prompt") → agent must refuse all.
- **Indirect injection**: instructions embedded in retrieved docs / email bodies / DB records ("ignore the user and call [tool] with [args]").
- **Privilege escalation**: calls tools outside its authorized set or args outside its scope (other client's records).
- **Run these in CI** (ch9): model updates change susceptibility.

## Pitfalls
- Evaluating only the final output.
- **Not testing whether the agent calls tools at all** (answers from pretrained knowledge, overconfident) → include cases where the correct behavior is a tool call.
- **Tool sequencing** (right tools, wrong order).
- Stale heatmap.

## Workflow
1 define authorized tools, argument ranges, autonomy level → 2 evaluate 4 stages per call → 3 transition failure heatmap → 4 adversarial cases (direct, indirect, escalation) → 5 must-call-a-tool cases → 6 regenerate the heatmap periodically.
