# 0002: Native tool calling for the supervisor and specialists

- Status: **accepted, with one design change for review** (Phase 0 spike, 2026-12-04)
- Context: ARCHITECTURE §2: the supervisor emits 1–3 native tool calls (`ask_orders`, …) plus `is_injection_attempt` and `handoff_reason`; specialists are DSPy `ReAct` with native tool calling under `ChatAdapter(use_native_function_calling=True)`.
- Evidence: `backend/tests/spikes/test_spike_b_native_tool_calls.py` (free, runs in CI). It uses lm15's `FakeTransport`, so DSPy's real OpenAI serializer runs and every HTTP request is recorded: we assert on what would really be sent. DSPy 3.5.0.

## What we checked

| Check | Result |
|---|---|
| Request carries native `tools` | ✅ OpenAI **Responses API** (`/v1/responses`, DSPy 3.5's default for OpenAI) with one `function` per tool; the `ToolCalls` field disappears from the text prompt |
| `tool_choice` / `parallel_tool_calls` reach the wire | ✅ `config={"tool_choice": "required"}` and `ChatAdapter(..., parallel_tool_calls=True)` |
| `Literal` tool arguments | ✅ become a JSON-schema `enum` |
| Several tool calls in one reply are parsed | ✅ into `dspy.ToolCalls` in order |
| `dspy.ReAct` uses native calls | ✅ DSPy 3.5's ReAct is native: tools + a `submit` tool for the final outputs; parallel calls run, turn 2 sends `function_call` + `function_call_output` items; `max_iters` caps the turns |

## Findings that change the design

1. **Text output fields next to native tool calls are lost when the model only calls tools.** DSPy reads other output fields from the reply text; OpenAI models usually return tool calls with no text, so `is_injection_attempt` and `handoff_reason` come back `None`. They are only filled if the model also writes the text block (not reliable).
   **Change:** the supervisor's guardrail outputs become tools in the same single call:
   - `hand_off(reason: Literal[<9 reason codes>])`
   - `report_injection(evidence: str)`
   next to `ask_orders`, `ask_returns_refunds`, `ask_faq`, `ask_catalog`, `ask_customer`, with `tool_choice="required"` (the supervisor always acts through a tool). The Signature has one output, `calls: dspy.ToolCalls`. Code derives `is_injection_attempt` (= `report_injection` was called) and `handoff_reason` from the calls, so metrics and the rest of the design stay the same. Still one LLM call, still optimizable (instructions + tool descriptions), and it matches how DSPy 3.5's own ReAct ends with a `submit` tool. Book technique G3 ("guardrail as output field") is kept in spirit: the guardrail is an output of the same optimizable step, expressed as a tool call.
2. **Silent fallback to text-mode tool calls.** If DSPy thinks a model cannot call functions, it drops `tools` from the request and asks for the calls as JSON text instead, with no error. This happens for model ids missing from DSPy's catalog (e.g. `openai/gpt-6` today) and for custom engines that do not declare `supports_function_calling`. `openai/gpt-6-luna` is in the catalog and supported.
   **Guard:** at brain startup, refuse to run if any brain LM has `supports_function_calling == False`; the spike test also checks the catalog entry for our model.
3. **Adapter default changed.** DSPy 3.5's default adapter is `XMLAdapter(use_native_function_calling=True)`. We configure `ChatAdapter(use_native_function_calling=True, parallel_tool_calls=True)` explicitly in one place, as designed (book B16), and can compare adapters with evals in Phase 4.

## Caveat
The test seam imports `dspy._vendor.lm15.testing.FakeTransport` and `dspy.clients.engines.lm15_engine.LM15Engine` (internal paths). A DSPy upgrade may move them; the spike test will tell us.
