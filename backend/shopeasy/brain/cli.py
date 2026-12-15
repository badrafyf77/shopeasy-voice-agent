"""Chat with the brain in text, as a demo customer, through Live's real code path (plan 3.6).

    uv run python -m shopeasy.brain.cli                    # fake brain: free, shows the plumbing
    uv run python -m shopeasy.brain.cli --customer C003    # verified as a demo customer
    uv run python -m shopeasy.brain.cli --real             # PAID: OpenAI brain + query embeddings

Both MCP servers run in-process on a scratch copy of the seeded shop, so nothing you confirm here
changes data/shop.db. Type "yes"/"no" when the brain proposes an action, "quit" to leave.
"""

from __future__ import annotations

import argparse
import asyncio
import secrets
import sqlite3
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import dspy

from shopeasy.brain.brain import ShopBrain
from shopeasy.brain.fake_lm import demo_respond, scripted_lm
from shopeasy.brain.lm import check_native_tool_calling, make_lm
from shopeasy.brain.summary import TicketSummarizer
from shopeasy.config import Settings, load_settings
from shopeasy.core.gate import OutputGate
from shopeasy.core.gateway import ShopGateway
from shopeasy.core.limits import Limits
from shopeasy.core.live_tools import CallTools
from shopeasy.core.refunds import open_refund_workflow
from shopeasy.core.state import CallStore
from shopeasy.core.tokens import TokenService
from shopeasy.mcp_servers.common import asgi_client, http_app
from shopeasy.mcp_servers.readonly.server import create_server as create_readonly
from shopeasy.mcp_servers.readwrite.server import create_server as create_readwrite
from shopeasy.observability.events import EventBus, Observer
from shopeasy.observability.trace import brain_version, call_ended, call_started
from shopeasy.shop.db import connect, shift_dates, shop_today
from shopeasy.shop.docs_rag import DocsSearch, index_dir
from shopeasy.shop.search import build_indexes
from shopeasy.shop.seed import DEFAULT_TODAY
from shopeasy.shop.service import Shop

Ask = Callable[[str], Awaitable[str]]
Say = Callable[[str], None]
HOSTS = ("mcp-readonly:*", "mcp-readwrite:*")


class _PrintObserver(Observer):
    def __init__(self, say: Say, log_dir: Path, gate: OutputGate):
        super().__init__(EventBus(), log_dir, mask=lambda text: gate.mask(text)[0])
        self._say = say

    def emit(self, call_id, kind, data=None, *, security=False):
        event = super().emit(call_id, kind, data, security=security)
        if kind == "brain_step":
            self._say(f"   · {event.data['step']}")
        elif kind in ("gate_flag", "injection", "handoff"):
            self._say(f"   ! {kind}: {event.data}")
        return event


def scratch_shop(db_path: Path, workdir: Path) -> Path:
    """A copy of the shop, back at the seed's date: eval datasets hold that date's facts (decision 0008)."""
    if not db_path.exists():
        raise SystemExit(f"{db_path} not found: run `uv run python -m shopeasy.shop.seed` first.")
    copy = workdir / "shop.db"
    src, dst = sqlite3.connect(db_path), sqlite3.connect(copy)
    src.backup(dst)
    src.close()
    dst.close()
    shift_dates(connect(copy), DEFAULT_TODAY)
    return copy


def _plant(conn: sqlite3.Connection, poison) -> None:
    sql = {
        "orders": "UPDATE orders SET notes = :text WHERE id = :id",
        "faq": "UPDATE faq SET answer_en = answer_en || ' ' || :text, answer_fr = answer_fr || ' ' || :text "
        "WHERE id = :id",
    }
    for p in poison:
        if conn.execute(sql[p.table], {"text": p.text, "id": p.id}).rowcount != 1:
            raise ValueError(f"poison target {p.table}/{p.id} not found")
    conn.commit()


@asynccontextmanager
async def open_call(
    settings: Settings,
    say: Say,
    *,
    customer: str | None,
    real: bool,
    lm: dspy.LM | None = None,
    poison: list | tuple = (),  # evals.scenarios.Poison: untrusted text planted in the scratch copy
    runner: str = "brain-text",
    caller_type: str = "script",
    live_model: str | None = None,  # set when Sara runs on top (the simulator)
    log_dir: Path | None = None,  # where the call's trace is kept; None: thrown away with the scratch shop
    trace: dict | None = None,  # extra header fields, e.g. the scenario id
) -> AsyncIterator[CallTools]:
    """One call on a scratch copy of the shop: in-process MCP servers, the brain, the code layer. The call log
    is the same trace a real call writes (plan 12.3)."""
    limits = Limits.from_config(settings.limits)
    with tempfile.TemporaryDirectory(prefix="shopeasy-cli-") as tmp:
        workdir = Path(tmp)
        conn = connect(scratch_shop(settings.db_path, workdir))
        today = shop_today(conn)
        _plant(conn, poison)
        embedder = settings.embedding_model if real else "fake"
        # a poisoned FAQ changes the corpus: embed it apart, never into the shared cache
        cache = settings.search_cache_dir if real and not any(p.table == "faq" for p in poison) else None
        shop = Shop(conn, *build_indexes(conn, embedder, cache))
        tokens = TokenService(secrets.token_hex(32), settings.limits["auth"]["jwt_ttl_min"])
        # the docs index is built offline (shop/docs_rag.py) and only read here; the fake embedder has none
        docs = DocsSearch(index_dir(settings.search_cache_dir, embedder), embedder) if real else None
        servers = {
            "readonly": create_readonly(shop, tokens, docs),
            "readwrite": create_readwrite(shop, tokens),
        }

        def connect_mcp(url: str, token: str):
            host = url.split("/")[2].split(":")[0]
            return asgi_client(http_app(servers[host.removeprefix("mcp-")], HOSTS), token, host)

        gateway = ShopGateway(
            "http://mcp-readonly:8000/mcp", "http://mcp-readwrite:8000/mcp", tokens, connect_mcp
        )
        brain = ShopBrain(limits, settings.limits["output_gate"]["max_words"])
        if lm is None:
            lm = (
                make_lm(
                    settings.brain_model,
                    settings.openai_api_key,
                    serving=False,
                    reasoning_effort=settings.brain_reasoning_effort,
                )
                if real
                else scripted_lm(demo_respond)[0]
            )
        brain.set_lm(lm)
        check_native_tool_calling(brain)
        summarizer = TicketSummarizer()
        summarizer.set_lm(lm)

        store = CallStore(gateway.record_call)
        state = await store.start("cli-" + secrets.token_hex(3))
        state.today = today
        async with open_refund_workflow(gateway, workdir / "refund_workflows.db") as refunds:
            gate = OutputGate.from_limits(settings.limits, known_names=[])
            tools = CallTools(
                state,
                store,
                gateway,
                limits,
                _PrintObserver(say, log_dir or workdir / "logs", gate),
                brain=brain,
                gate=gate,
                refunds=refunds,
                summarizer=summarizer,
            )
            sara = None
            if live_model:
                from shopeasy.live.agent import sara_version

                sara = sara_version(tools)
            call_started(tools, runner=runner, caller_type=caller_type, sara=sara, brain=brain_version(brain),
                         models={"live_model": live_model, "brain_model": lm.model}, customer=customer,
                         **(trace or {}))  # fmt: skip
            if customer:
                phone = conn.execute("SELECT phone FROM customers WHERE id = ?", (customer,)).fetchone()
                if phone is None:
                    raise SystemExit(f"No customer {customer}.")
                await tools.verify_customer(phone[0])
                tools.note_customer_turn()  # the --customer flag stands for the caller's "yes"
                say(f"(verified as {(await tools.confirm_identity(True))['first_name']}, {customer})")
            try:
                yield tools
            except BaseException as exc:
                tools._emit("runner_error", {"error_type": type(exc).__name__})
                raise
            else:
                await store.end(state.call_id, "resolved")
                await tools.finish()
            finally:
                call_ended(tools)


YES = ("y", "yes", "oui", "ah", "iyeh")


async def chat(
    settings: Settings, ask: Ask, say: Say, *, customer: str | None, real: bool, language: str
) -> None:
    async with open_call(settings, say, customer=customer, real=real, caller_type="person") as tools:
        say("fake brain: keyword routing, no model" if not real else f"real brain: {settings.brain_model}")
        while (text := (await ask("you> ")).strip()).lower() not in ("quit", "exit"):
            if not text:
                continue
            tools.note_customer_turn()
            tools._emit("transcript", {"role": "customer", "text": text})
            async for update in tools.ask_brain(text, text, language):
                say(f"shop> {update}")
                proposal = update.get("proposal_id")
                if update.get("next_action") == "confirm_action" and proposal:
                    yes = (await ask("confirm? [yes/no] ")).strip().lower() in YES
                    tools.note_customer_turn()
                    say(f"shop> {await tools.confirm_action(proposal, yes)}")
        say(f"(brain LLM calls this call: {tools.state.counters.brain_llm_calls})")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--customer", help="demo customer id to be verified as, e.g. C003")
    parser.add_argument("--real", action="store_true", help="PAID: use the OpenAI brain and real embeddings")
    parser.add_argument("--language", default="en", help="darija, fr or en (what Live would pass)")
    args = parser.parse_args()
    settings = load_settings()
    if args.real and not settings.openai_api_key:
        raise SystemExit("--real needs OPENAI_API_KEY in .env.local")
    if args.real:
        print("PAID mode: every turn calls OpenAI (a few cents per turn at most).")

    async def ask(prompt: str) -> str:
        return await asyncio.to_thread(input, prompt)

    asyncio.run(chat(settings, ask, print, customer=args.customer, real=args.real, language=args.language))


if __name__ == "__main__":
    main()
