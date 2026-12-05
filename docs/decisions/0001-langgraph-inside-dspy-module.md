# 0001: LangGraph graph inside a `dspy.Module` (design A)

- Status: **accepted** (Phase 0 spike, 2026-12-04)
- Context: ARCHITECTURE §2 runs the brain as a LangGraph graph whose LLM steps are DSPy predictors, wrapped in one `dspy.Module` (`ShopBrain`) so DSPy optimizers (BootstrapFewShot, GEPA) see and tune every predictor. Fallback (design B) was LangGraph + LangChain agents at runtime with DSPy offline only.
- Evidence: `backend/tests/spikes/test_spike_a_langgraph_in_dspy.py` (free, DummyLM, runs in CI). Versions: DSPy 3.5.0, LangGraph 1.2.25, MLflow 3.18.0.

## What we checked

| Check | Result |
|---|---|
| Predictors used inside graph nodes are visible to DSPy (`named_predictors()`) | ✅ when they are attributes of the module and nodes call `self.<predictor>.acall(...)` |
| DSPy traces are captured inside async nodes, including parallel `Send` branches | ✅ all 3 calls land in `dspy.settings.trace` (contextvars propagate into LangGraph tasks) |
| A compile with a fake LM updates the predictors the graph uses | ✅ BootstrapFewShot adds demos to all 3 predictors; the compiled program's graph calls the compiled predictors, not the student's; `save`/`load` round-trips |
| MLflow sees one trace | ✅ one trace: `Brain.forward` → `LangGraph` → node spans → 3 `Predict` spans |

## Decision

Keep **design A**. Rules for Phase 3 (`ShopBrain`):

1. **Build the graph per call** (`_build_graph()` ≈ 1 ms), never store a compiled graph on the module. Optimizers deep-copy the module; a deep-copied compiled LangGraph breaks (`InvalidUpdateError: Expected dict, got <object object>`), and bootstrapping silently finds 0 traces. The SQLite checkpointer object lives outside the module and is passed to `compile()` each time.
2. Never name a module attribute `_compiled`: DSPy sets `program._compiled = True` after compiling.
3. `aforward` is the real implementation (serving uses `acall`). `forward` = `asyncio.run(self.aforward(...))` for optimizers and `dspy.Evaluate`, which call programs synchronously from threads without a running loop.
4. Call `mlflow.dspy.autolog()` and `mlflow.langchain.autolog()` **once at startup, before any `dspy.context(...)`**: autolog adds its callback to the global settings, and a context opened earlier hides it (no DSPy spans). Tests call `mlflow.flush_trace_async_logging()` before reading traces.

## Verified in Phase 3
- `ShopBrain` follows rules 1–4; `Module.deepcopy()` of the real brain still runs (`tests/brain/test_brain.py`).
- `interrupt()` + `AsyncSqliteSaver` resume with a graph built per use, across a restart (refund workflow,
  `tests/core/test_refunds.py`). That graph is separate from the brain (no LLM), so it is not on the module.
- One MLflow trace per brain call, checked in the compose MLflow UI.
- Tests: DSPy lets only the first async task call `dspy.configure` (MLflow autolog does), so `conftest.py`
  releases that owner after each test. Production enables autolog once, in the lifespan.

Still to verify (Phase 9): GEPA on the real `ShopBrain`.
