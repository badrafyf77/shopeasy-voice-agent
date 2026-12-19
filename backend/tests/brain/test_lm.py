import dspy.lm15
from shopeasy.brain.lm import make_lm


def test_modal_brain_and_judge_can_use_separate_endpoints(monkeypatch):
    monkeypatch.setattr(dspy.lm15, "_registered", {})
    model = "modal/deepseek-ai/DeepSeek-V4.1-Flash-1214-Fast"
    brain_url = "https://brain.example/v1"
    judge_url = "https://judge.example/v1"
    monkeypatch.setenv("MODAL_BRAIN_MODEL", model)
    monkeypatch.setenv("MODAL_BRAIN_BASE_URL", brain_url)
    monkeypatch.setenv("MODAL_BASE_URL", judge_url)
    monkeypatch.setenv("MODAL_KEY", "test-key")
    monkeypatch.setenv("MODAL_SECRET", "test-secret")

    brain = make_lm(model, "", serving=True)
    judge = make_lm("modal/deepseek-ai/DeepSeek-V4.1-Flash-1214", "", serving=True)

    assert brain.kwargs["api_base"] == brain_url
    assert judge.kwargs["api_base"] == judge_url
    assert brain.supports_function_calling and judge.supports_function_calling
