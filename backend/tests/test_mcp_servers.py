"""L0: both MCP servers over HTTP (in-process ASGI) with real JWTs. Free: fake embedder, no LLM."""

import json

import dspy
import httpx2
import pytest
from shopeasy.core.tokens import TokenService
from shopeasy.shop.docs_rag import corpus

from tests.mcp_harness import connected, raw_status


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


# --- DSPy ---------------------------------------------------------------------------------


async def test_dspy_tools_from_our_mcp_server(apps, tokens):
    async with connected(apps["ro"], tokens.issue("call-1", "C001"), "mcp-readonly") as c:
        tools = {t.name: dspy.Tool.from_mcp_tool(c, t) for t in (await c.list_tools()).tools}
        assert set(tools) == {
            "list_my_orders", "get_order", "track_delivery", "get_return_policy",
            "search_faq", "search_docs", "search_products", "get_product", "find_customer_by_phone", "demo_customers",
        }  # fmt: skip
        assert "max_price_dh" in tools["search_products"].args
        orders = json.loads(await tools["list_my_orders"].acall())
        assert len(orders["orders"]) == 2


async def test_identity_lookup_and_call_records_are_system_only(apps, tokens):
    customer = tokens.issue("call-1", "C001")
    assert error(await ro(apps, customer, "find_customer_by_phone", phone="0612345678")) == "forbidden"
    assert error(await rw(apps, customer, "record_call", started_at="2026-12-01T10:00:00")) == "forbidden"

    phone = apps["shop"].conn.execute("SELECT phone FROM customers WHERE id = 'C001'").fetchone()[0]
    system = tokens.issue("call-9", system=True)
    assert ok(await ro(apps, system, "find_customer_by_phone", phone=phone)) == {
        "found": True,
        "customer_id": "C001",
        "first_name": "Yasmine",
    }
    assert ok(await ro(apps, system, "find_customer_by_phone", phone="0600000001")) == {"found": False}
    assert error(await ro(apps, system, "find_customer_by_phone", phone="+212 6")) == "invalid_phone"

    await rw(apps, system, "record_call", started_at="2026-12-01T10:00:00")
    await rw(apps, system, "record_call", started_at="2026-12-01T10:00:00", ended_at="2026-12-01T10:05:00",
             customer_id="C001", language="darija", outcome="resolved")  # fmt: skip
    row = apps["shop"].conn.execute("SELECT * FROM calls WHERE id = 'call-9'").fetchone()
    assert (row["customer_id"], row["outcome"], row["ended_at"]) == (
        "C001",
        "resolved",
        "2026-12-01T10:05:00",
    )


async def test_page_reads_go_through_mcp_with_a_system_token(apps, tokens):
    from tests.mcp_harness import harness_gateway

    customer = tokens.issue("call-1", "C001")
    assert error(await ro(apps, customer, "demo_customers")) == "forbidden"
    assert error(await rw(apps, customer, "list_tickets")) == "forbidden"
    assert error(await rw(apps, customer, "list_notifications", customer_id="C001")) == "forbidden"

    gateway = harness_gateway(apps, tokens)
    assert (await gateway.demo_customers())[0]["customer_id"] == "C001"
    await gateway.create_ticket("call-1", "C001", "asks_for_human", "wants a person")
    [ticket] = await gateway.list_tickets()
    assert ticket["reason_code"] == "asks_for_human"
    assert error(await rw(apps, customer, "close_ticket", ticket_id=ticket["ticket_id"])) == "forbidden"
    assert (await gateway.close_ticket(ticket["ticket_id"]))["status"] == "closed"
    assert await gateway.list_tickets() == []
    await gateway.notify("RF-1", "C001", "Refund approved", "Your refund is on its way.")
    assert (await gateway.inbox("C001"))[0]["title"] == "Refund approved"


async def test_search_docs_returns_whole_sections_with_their_source(apps, tokens):
    out = ok(
        await ro(
            apps,
            tokens.issue("call-1"),
            "search_docs",
            query="How do I return an item? How to start a return",
        )
    )
    assert len(out["passages"]) == 8
    assert out["passages"][0]["source"] == "03-returns.md § 5. How to start a return"
    assert out["passages"][0]["text"] == dict(corpus())[out["passages"][0]["source"]]


async def test_search_docs_says_when_the_docs_are_not_indexed(apps, tokens):
    """The specialist gets a readable error and can use search_faq."""
    apps["shop"].docs = None
    assert error(await ro(apps, tokens.issue("call-1"), "search_docs", query="tv")) == "docs_unavailable"
