"""LMs and the adapter for the brain, set in one place (book B6, B16, H6; decision 0002)."""

from __future__ import annotations

import os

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
    if model.startswith("modal/"):  # served on Modal, OpenAI-compatible; auth is Bearer <key>.<secret>
        url_var = "MODAL_BRAIN_BASE_URL" if model == os.getenv("MODAL_BRAIN_MODEL") else "MODAL_BASE_URL"
        api_base = os.environ[url_var]
        _register_modal()
        api_key = f"{os.environ['MODAL_KEY']}.{os.environ['MODAL_SECRET']}"
        extra["api_base"] = api_base
    return dspy.LM(model, api_key=api_key, temperature=1.0, max_tokens=16000, cache=not serving,
                   num_retries=num_retries, **extra)  # fmt: skip


def _register_modal() -> None:
    """Declare native tool support for models served on Modal."""
    from dspy._vendor.lm15.compat import OpenAIChatCompat
    from dspy._vendor.lm15.features import AccessPolicy
    from dspy._vendor.lm15.registry import ProviderDefinition
    from dspy.lm15 import ModelSupport, register_provider

    # The registration stays the same for all LMs. Each LM uses its explicit api_base.
    access = AccessPolicy(
        provider="modal",
        env_keys=("MODAL_API_KEY",),
        base_url=os.getenv("MODAL_BASE_URL") or os.environ["MODAL_BRAIN_BASE_URL"],
    )
    definition = ProviderDefinition.chat(
        access, compat=OpenAIChatCompat.preset("vllm")
    )  # Modal serves with vLLM
    register_provider(
        definition, supports=ModelSupport(function_calling=True, reasoning=True, response_schema=True)
    )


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
