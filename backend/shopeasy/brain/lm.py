"""LMs and the adapter for the brain, set in one place (book B6, B16, H6; decision 0002)."""

from __future__ import annotations

import dspy

# Native tool calls, several per reply (decision 0002). DSPy 3.5's default is XMLAdapter.
ADAPTER = dspy.ChatAdapter(use_native_function_calling=True, parallel_tool_calls=True)


def make_lm(
    model: str,
    api_key: str,
    *,
    serving: bool,
    reasoning_effort: str | None = None,
    timeout_s: float | None = None,
    num_retries: int = 3,
) -> dspy.LM:
    """OpenAI reasoning models need temperature 1 and a large max_tokens in DSPy (book ch2).
    Serving runs without DSPy's cache (H6): every call must reach the model; dev and optimizer runs
    keep it, so a rerun costs nothing. `timeout_s` bounds one request (a stuck one raises LMTransportError)."""
    extra = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}  # unset: the model's default
    if timeout_s:
        extra["timeout"] = timeout_s
    return dspy.LM(model, api_key=api_key, temperature=1.0, max_tokens=16000, cache=not serving,
                   num_retries=num_retries, **extra)  # fmt: skip


def configure_serving_cache() -> None:
    dspy.configure_cache(enable_disk_cache=False, enable_memory_cache=False)


def check_native_tool_calling(program: dspy.Module) -> None:
    """Refuse to start if a brain LM cannot do native function calling: DSPy would silently switch to
    text-mode tool calls (decision 0002)."""
    for name, predictor in program.named_predictors():
        lm = predictor.lm or dspy.settings.lm
        if lm is None:
            raise RuntimeError(f"brain predictor {name} has no LM")
        if not lm.supports_function_calling:
            raise RuntimeError(f"{lm.model} (predictor {name}) does not support native function calling")
