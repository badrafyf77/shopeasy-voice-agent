from unittest.mock import patch

from shopeasy.config import load_limits, load_settings


def test_defaults_bind_to_loopback_and_load_limits():
    with patch.dict("os.environ", {}, clear=True):
        s = load_settings()

    assert (s.backend_host, s.backend_port) == ("127.0.0.1", 8000)
    assert set(s.allowed_origins) == {
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    }
    assert s.brain_model == "modal/deepseek-ai/DeepSeek-V4.1-Flash-1214-Fast"
    assert s.brain_reasoning_effort is None
    assert s.limits["brain"]["specialist_react_turns"] == 4


def test_env_overrides_win():
    env = {
        "SHOPEASY_BACKEND_HOST": "0.0.0.0",
        "SHOPEASY_BACKEND_PORT": "9000",
        "SHOPEASY_ALLOWED_ORIGINS": "http://a.test, http://b.test",
        "OPENAI_API_KEY": "sk-test-not-real",
    }
    with patch.dict("os.environ", env, clear=True):
        s = load_settings()

    assert (s.backend_host, s.backend_port) == ("0.0.0.0", 9000)
    assert s.allowed_origins == ("http://a.test", "http://b.test")
    assert s.openai_api_key == "sk-test-not-real"


def test_secrets_are_not_in_repr():
    env = {"OPENAI_API_KEY": "sk-secret", "GOOGLE_API_KEY": "g-secret", "SHOPEASY_JWT_SECRET": "jwt-secret"}
    with patch.dict("os.environ", env, clear=True):
        text = repr(load_settings())

    assert "secret" not in text


def test_limits_match_architecture_section_4():
    limits = load_limits()

    assert limits["brain"] == {
        "specialist_react_turns": 4,
        "parallel_specialists": 3,
        "llm_calls_per_call": 40,
        "lm_step_timeout_s": 8,
    }
    assert limits["ask_brain"]["timeout_s"] == 20
    assert limits["ask_brain"]["turn_budget_s"] == 28
    assert limits["ask_brain"]["min_retry_s"] == 5
    assert (limits["call"]["warning_min"], limits["call"]["end_min"]) == (13, 15)
    assert limits["counters"] == {
        "injection_attempts_end_call": 3,
        "identity_failures_handoff": 3,
        "unresolved_attempts_offer_human": 2,
    }
    assert "Jumia" in limits["output_gate"]["competitors"]


def test_real_env_beats_env_local_which_beats_env(tmp_path, monkeypatch):
    from shopeasy.config.settings import load_env_files

    (tmp_path / ".env").write_text("SE_T_A=env\nSE_T_B=env\nSE_T_C=env\n")
    (tmp_path / ".env.local").write_text("SE_T_A=local\nSE_T_B=local\n")
    for k in ("SE_T_A", "SE_T_B", "SE_T_C"):  # setenv first, so teardown removes what load_dotenv sets
        monkeypatch.setenv(k, "")
        monkeypatch.delenv(k)
    monkeypatch.setenv("SE_T_A", "shell")
    load_env_files(tmp_path)
    import os

    assert (os.environ["SE_T_A"], os.environ["SE_T_B"], os.environ["SE_T_C"]) == ("shell", "local", "env")
