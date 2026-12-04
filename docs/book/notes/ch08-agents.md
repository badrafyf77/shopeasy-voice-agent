# Ch 8 — Building AI Agents (notes)

Source: `docs/book/chapters/ch08.md`. DSPy's edge for agents: you can **evaluate and optimize** agent behavior (not "YOLO mode").

## Definitions
- **Agent = tools + loop + goal** (stopping condition + definition of good). Workflow: you design the path. Agent: you design the environment, the agent picks the path.
- Workflows → evaluate each step. Agents → **evaluate the whole trajectory**.
- Mix both: e.g. Claude Code skills = deterministic workflows (Markdown prompts optimizable with `optimize_anything`).

## Anthropic's 6 patterns (spectrum)
1. Prompt chaining (workflow) · 2. Routing (workflow; e.g. support tickets → billing/tech/general, easy→cheap model) · 3. Parallelization (voting=`majority`, sectioning=`Parallel`) · 4. Orchestrator-workers (bridge) · 5. Evaluator-optimizer (bridge; ≈`Refine`) · 6. Fully autonomous agent (`ReAct`).
- **Start with workflows.** Use agents only when the path is unpredictable. Agent with 5 steps = 6 calls vs 2-step workflow = 1/3 cost.
- Table 8-1: customer query routing → **workflow (router)**; **customer service with tools → agent (ReAct)** (dynamic tool selection, multiturn).

## Tools
- Start with **2–3 well-designed tools**; too many → confusion, hallucinated args, wasted iterations.
- Any Python callable → auto `dspy.Tool` from **name, docstring, type hints**. Explicit: `dspy.Tool(func=f, name="search_docs", desc="...", arg_desc={"query": "..."})` (rarely needed).
- Tool quality > clever prompting: clear names, specific descriptions, typed args.

## ReAct
- `dspy.ReAct("question -> answer", tools=[...], max_iters=10)`. Each iter: sees inputs + trajectory → `next_thought`, `next_tool_name` (incl. `finish`), `next_tool_args` JSON → observation appended. On finish → ChainOfThought extraction of Signature outputs (two-phase).
- Any Signature: `"customer_query, customer_id -> response, escalation_needed: bool"` (8 iters) — **the book's customer-service agent shape**.
- **Subagents as tools**: a tool function calls another ReAct (`fact_checker`) and returns a formatted string; parent trajectory shows one call; capture worker trajectory inside the tool for evaluation.
- Framework comparison (LangChain `create_agent` + `@tool`, Pydantic AI `@agent.tool_plain`, OpenAI Agents SDK `@function_tool` + Runner, CrewAI roles/backstory/Task/Crew): DSPy = contract+tools+limit in one place, plain-function tools, model-independent, optimizable.

## Trajectories
- Flat dict `thought_i, tool_name_i, tool_args_i, observation_i`.
- Overflow → `truncate_trajectory` drops oldest call (4 keys), up to 3 tries; override to summarize instead.
- **Trajectory metric** (efficiency): correct=0 → 0; ≤2 tool calls → 1.0; ≤4 → 0.8; else 0.5. Optimize with BootstrapFewShot/GEPA → accurate AND efficient (fewer cautious calls → lower latency).

## MCP
- `dspy.Tool.from_mcp_tool(session, tool)` for each of `await session.list_tools()`; `StdioServerParameters(command="python", args=[...])`, `stdio_client`, `ClientSession`; run with **`await agent.acall(...)`** (async tools).
- `dspy.Tool.from_langchain(tool)` (async → `acall`, or `dspy.configure(allow_tool_async_sync_conversion=True)`).
- Write tools once as MCP server, use from any framework.

## Retrieval
- `dspy.retrievers.Embeddings(embedder=dspy.Embedder("openai/text-embedding-3-small", dimensions=512), corpus=[...], k=3)` → `search(q).passages`. Brute force <20k docs, FAISS above. No infra; great for prototyping.
- **Fixed RAG** (`SimpleRAG`: retrieve → CoT `"context, question -> response"`) = predictable path. **Agentic RAG**: same retriever as a ReAct tool → just-in-time; can refine query or skip search. File list/grep/read tools = also just-in-time retrieval; return metadata (paths, timestamps).
- Production: Qdrant via `dspy_qdrant.QdrantRM` + small adapter returning `dspy.Prediction(passages=...)`. ColBERTv2 (late interaction, token-level). RRF to merge rankings from multiple backends (implement yourself).
- Web search tool (Tavily) returns title+URL+content (metadata for relevance + citations).
- **Multi-hop**: ReAct with retrieval tools (flexible, variable cost; set limit) OR custom `MultiHop` module with fixed `num_hops` (generate_query → retrieve → integrate new_notes → respond; returns notes + sources). Start with ReAct; fix budget when needed.

## Memory (5 needs: facts about me · session instruction · cross-session instruction · search past interactions · forget)
- DSPy calls are isolated → must be explicit about history.
- **`dspy.History`**: Signature field `history: dspy.History = dspy.InputField()`; `dspy.History(messages=[{"question": ..., "answer": ...}])`; **keys must match Signature fields**. Fine for short conversations.
- **Memory editing — `HistoryEditor`**: keep last N turns verbatim, summarize expired turns with `SummarizeOldTurns(previous_summary, turns -> summary)` ("preserve goals, constraints, unresolved issues, corrections; newest wins; don't invent"); `build()` inserts summary as first message.
- **Editing tool results**: keep `result.trajectory` for logs, store only `result.answer` in history; extract needed facts before dropping raw payloads.
- **Mem0**: `store_memory`, `search_memories`, `get_all_memories` tools (user_id-scoped); agent decides. Graph memory via Neo4j optional.
- **RLM** for large accumulated observations/documents: many cheap focused sub-LM calls; filesystem-as-memory idea.

## Principles
Start with workflows · good tools > clever prompting · memory is context engineering (History short; Mem0 cross-session; RAG for docs; RLM for overflow).

## For ShopEasy
- Router = workflow; Orders/Refunds/FAQ specialists = small ReAct agents (2–4 tools each) exposed **as tools/subagents** to the supervisor, OR a code-routed workflow (router → specialist) — the book prefers the workflow when the path is predictable and latency matters (voice!).
- `HistoryEditor` keep-last-3 + summary for the call; store only answers, not raw tool JSON.
- Identity-verified `customer_id` injected as input (not tool arg chosen by LLM) → least privilege.
- MCP servers → `Tool.from_mcp_tool` + `acall` (we're async FastAPI anyway).
- FAQ: `dspy.retrievers.Embeddings` over FAQ/policy corpus (no infra); fixed RAG for FAQ path.
- Trajectory efficiency metric directly lowers voice latency.
- Mem0-style cross-session customer memory = optional stretch (privacy!).
