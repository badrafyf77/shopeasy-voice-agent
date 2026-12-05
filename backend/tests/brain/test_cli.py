import dataclasses
import sqlite3

from shopeasy.brain.cli import chat
from shopeasy.config import load_settings


async def test_cli_fake_mode_runs_a_whole_call_on_a_scratch_copy(shop_db):
    settings = dataclasses.replace(load_settings(), db_path=shop_db)

    def status():
        with sqlite3.connect(shop_db) as c:
            return c.execute("SELECT id, status FROM orders WHERE customer_id = 'C003'").fetchall()

    before = status()
    lines = iter(["where is my order", "is delivery free", "quit"])
    out = []

    async def ask(prompt):
        return next(lines)

    await chat(settings, ask, out.append, customer="C003", real=False, language="darija")
    text = "\n".join(out)
    assert "verified as Salma" in text
    assert "   · supervisor" in text and "   · orders" in text and "   · faq" in text
    assert text.count("'status': 'answered'") == 2 and "(fake brain)" in text
    assert status() == before  # the real shop file was not touched
