import pytest
from shopeasy.shop.seed import seed

pytest_plugins = ["tests.mcp_harness"]  # MCP fixtures: apps, tokens, clock


@pytest.fixture(scope="session")
def seeded_template(tmp_path_factory):
    path = tmp_path_factory.mktemp("shop") / "template.db"
    seed(path)
    return path


@pytest.fixture
def shop_db(seeded_template, tmp_path):
    """A fresh copy of the seeded shop per test (tests may write to it)."""
    import sqlite3

    path = tmp_path / "shop.db"
    src, dst = sqlite3.connect(seeded_template), sqlite3.connect(path)
    src.backup(dst)
    src.close()
    dst.close()
    return path


@pytest.fixture(autouse=True)
def _dspy_configure_owner_per_test():
    """DSPy lets only the first async task call dspy.configure (MLflow autolog does). Production does it
    once at startup; each test runs in its own task, so release the owner after every test."""
    yield
    import importlib

    dspy_settings = importlib.import_module("dspy.dsp.utils.settings")  # the module, not the instance
    dspy_settings.config_owner_async_task = dspy_settings.config_owner_thread_id = None
