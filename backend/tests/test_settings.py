from unittest.mock import patch

from shopeasy.config import load_limits, load_settings


def test_defaults_bind_to_loopback_and_load_limits():
    with patch.dict("os.environ", {}, clear=True):
        s = load_settings()

    assert (s.backend_host, s.backend_port) == ("127.0.0.1", 8000)
    assert s.live_ws_url == "ws://127.0.0.1:8000/live"
    assert s.brain_model == "openai/gpt-6-luna"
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

    assert s.backend_host == "0.0.0.0"
    assert s.live_ws_url == "ws://127.0.0.1:9000/live"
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
    }
    assert limits["ask_shop"]["timeout_s"] == 12
    assert (limits["call"]["warning_min"], limits["call"]["end_min"]) == (13, 15)
    assert limits["counters"] == {
        "injection_attempts_end_call": 3,
        "identity_failures_handoff": 3,
        "unresolved_attempts_offer_human": 2,
    }
    assert "Jumia" in limits["output_gate"]["competitors"]
