"""L0: both MCP servers over HTTP (in-process ASGI) with real JWTs. Free: fake embedder, no LLM."""

import json
from contextlib import asynccontextmanager

import dspy
import httpx2
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from shopeasy.core.tokens import TokenService
from shopeasy.mcp_servers.common import http_app
from shopeasy.mcp_servers.readonly.server import create_server as create_readonly
from shopeasy.mcp_servers.readwrite.server import create_server as create_readwrite
from shopeasy.shop.db import connect
from shopeasy.shop.search import build_indexes
from shopeasy.shop.service import Shop

SECRET = "mcp-test-secret-" + "z" * 32
HOSTS = ("mcp-readonly:*", "mcp-readwrite:*")


class Clock:
    t = 1_800_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def tokens(clock):
    return TokenService(SECRET, 15, now=clock)


@pytest.fixture
def apps(shop_db, tokens):
    """App factories: a Starlette lifespan runs once per app, so each connection gets a fresh app."""
    conn = connect(shop_db)
    shop = Shop(conn, *build_indexes(conn, "fake", None))
    return {
        "ro": lambda: http_app(create_readonly(shop, tokens), HOSTS),
        "rw": lambda: http_app(create_readwrite(shop, tokens), HOSTS),
        "shop": shop,
    }


@asynccontextmanager
async def connected(make_app, token, host):
    app = make_app()
    http = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app),
        headers={"Authorization": f"Bearer {token}"} if token else {},
    )
    async with app.router.lifespan_context(app):
        async with Client(streamable_http_client(f"http://{host}:8000/mcp", http_client=http)) as client:
            yield client


async def raw_status(make_app, token, host="mcp-readonly") -> int:
    """HTTP status of a bare tools/list request, to see auth and host checks directly."""
    app = make_app()
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with app.router.lifespan_context(app):
        http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url=f"http://{host}:8000")
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        return (await http.post("/mcp", json=body, headers=headers)).status_code


async def ro(apps, token, tool, **args):
    async with connected(apps["ro"], token, "mcp-readonly") as c:
        return await c.call_tool(tool, args)


async def rw(apps, token, tool, **args):
    async with connected(apps["rw"], token, "mcp-readwrite") as c:
        return await c.call_tool(tool, args)


def ok(result):
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


def error(result):
    """Our refusal code: the SDK sends 'Error executing tool <name>: <code>: <message>'."""
    assert result.is_error
    return result.content[0].text.split(": ")[1]


def order_of(apps, cid, status):
    return (
        apps["shop"]
        .conn.execute("SELECT id FROM orders WHERE customer_id = ? AND status = ? ORDER BY id", (cid, status))
        .fetchone()[0]
    )


# --- authentication ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "make_token",
    [
        lambda t: None,
        lambda t: "not-a-jwt",
        lambda t: TokenService("another-secret-" + "q" * 32).issue("call-1", "C001"),
    ],
    ids=["missing", "garbage", "wrong-secret"],
)
async def test_requests_without_a_valid_token_are_refused(apps, tokens, make_token):
    assert await raw_status(apps["ro"], make_token(tokens)) == 401
    assert await raw_status(apps["rw"], make_token(tokens), "mcp-readwrite") == 401
    assert await raw_status(apps["ro"], tokens.issue("call-1")) == 200


async def test_expired_token_is_refused(apps, tokens, clock):
    token = tokens.issue("call-1", "C001")
    clock.t += 15 * 60
    assert await raw_status(apps["ro"], token) == 401


async def test_unknown_host_header_is_refused(apps, tokens):
    assert await raw_status(apps["ro"], tokens.issue("call-1"), host="evil.example") == 421


async def test_health_needs_no_token(apps):
    app = apps["ro"]()
    http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://mcp-readonly:8000")
    assert (await http.get("/health")).json() == {"ok": True, "server": "shopeasy-readonly"}


# --- readonly ---------------------------------------------------------------------------------------


async def test_anonymous_caller_gets_faq_and_catalog_but_no_orders(apps, tokens):
    anon = tokens.issue("call-1")
    assert (
        ok(await ro(apps, anon, "search_faq", query="can I pay cash on delivery"))["results"][0]["faq_id"]
        == "FAQ04"
    )
    products = ok(await ro(apps, anon, "search_products", query="running shoes", category="shoes"))[
        "products"
    ]
    assert products[0]["name"] == "Running shoes AirRun"
    assert error(await ro(apps, anon, "list_my_orders")) == "identity_not_verified"


async def test_customer_id_comes_from_the_token_only(apps, tokens):
    async with connected(apps["ro"], tokens.issue("call-1"), "mcp-readonly") as c:
        tools = (await c.list_tools()).tools
    assert all("customer_id" not in t.input_schema.get("properties", {}) for t in tools)

    c1 = tokens.issue("call-1", "C001")
    mine = ok(await ro(apps, c1, "list_my_orders"))["orders"]
    assert {o["order_id"] for o in mine} == {
        order_of(apps, "C001", "delivered"),
        order_of(apps, "C001", "shipped"),
    }
    someone_else = order_of(apps, "C002", "confirmed")
    assert error(await ro(apps, c1, "get_order", order_id=someone_else)) == "order_not_found"
    assert error(await ro(apps, c1, "track_delivery", order_id=someone_else)) == "order_not_found"


async def test_tool_argument_validation(apps, tokens):
    anon = tokens.issue("call-1")
    assert (await ro(apps, anon, "search_products", query="tv", category="weapons")).is_error
    assert (await ro(apps, anon, "search_products", query="tv", max_price_dh=-5)).is_error


# --- readwrite --------------------------------------------------------------------------------------


async def test_cancellation_needs_confirmation_and_the_second_factor(apps, tokens):
    oid = order_of(apps, "C003", "pending")
    verified = tokens.issue("call-7", "C003")
    proposal = ok(await rw(apps, verified, "propose_cancellation", order_id=oid))
    pid = proposal["proposal_id"]

    assert error(await rw(apps, verified, "execute_proposal", proposal_id=pid, confirmed=True)) == (
        "second_factor_required"
    )
    second_factor = tokens.issue("call-7", "C003", write_orders=[oid])
    assert (
        error(await rw(apps, second_factor, "execute_proposal", proposal_id=pid, confirmed=False))
        == "not_confirmed"
    )
    other_call = tokens.issue("call-8", "C003", write_orders=[oid])
    assert error(await rw(apps, other_call, "execute_proposal", proposal_id=pid, confirmed=True)) == (
        "proposal_not_found"
    )
    assert ok(await rw(apps, second_factor, "execute_proposal", proposal_id=pid, confirmed=True))[
        "order_status"
    ] == ("cancelled")


async def test_anonymous_cannot_propose_but_can_open_a_ticket(apps, tokens):
    anon = tokens.issue("call-1")
    oid = order_of(apps, "C003", "pending")
    assert error(await rw(apps, anon, "propose_cancellation", order_id=oid)) == "identity_not_verified"
    ticket = ok(
        await rw(apps, anon, "create_ticket", reason_code="identity_failed", summary="3 failed attempts")
    )
    assert ticket["ticket_id"].startswith("TK-")


async def test_notifications_need_the_system_scope(apps, tokens):
    customer = tokens.issue("call-1", "C001")
    assert (
        error(await rw(apps, customer, "add_notification", customer_id="C002", title="x", body="y"))
        == "forbidden"
    )
    system = tokens.issue("workflow-1", system=True)
    assert ok(await rw(apps, system, "add_notification", customer_id="C002", title="Refund", body="Approved"))


# --- DSPy (book F4) ---------------------------------------------------------------------------------


async def test_dspy_tools_from_our_mcp_server(apps, tokens):
    async with connected(apps["ro"], tokens.issue("call-1", "C001"), "mcp-readonly") as c:
        tools = {t.name: dspy.Tool.from_mcp_tool(c, t) for t in (await c.list_tools()).tools}
        assert set(tools) == {
            "list_my_orders", "get_order", "track_delivery", "get_return_policy",
            "search_faq", "search_products", "get_product",
        }  # fmt: skip
        assert "max_price_dh" in tools["search_products"].args
        orders = json.loads(await tools["list_my_orders"].acall())
        assert len(orders["orders"]) == 2
