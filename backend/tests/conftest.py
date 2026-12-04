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
