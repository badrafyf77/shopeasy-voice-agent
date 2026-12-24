"""The code layer's door to the shop: MCP calls with tokens minted per call and per purpose.

- identity lookups and call records: `system` token for this call;
- executing a proposal: a one-off `write` token for that proposal's order (decision 0003: minted only
  here, after the customer's explicit yes; specialists only ever hold read tokens);
- tickets: the caller's own token (anonymous or verified).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from shopeasy.brain.tools import ShopSession
from shopeasy.core.state import CallState
from shopeasy.core.tokens import TokenService

Connect = Callable[[str, str], AbstractAsyncContextManager[Client]]


class ShopToolError(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


@asynccontextmanager
async def http_connect(url: str, token: str):
    http = httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=10)
    async with Client(streamable_http_client(url, http_client=http)) as client:
        yield client


class ShopGateway:
    def __init__(
        self, readonly_url: str, readwrite_url: str, tokens: TokenService, connect: Connect = http_connect
    ):
        self.ro, self.rw, self.tokens, self._connect = readonly_url, readwrite_url, tokens, connect

    async def _call(self, url: str, token: str, tool: str, args: dict) -> dict:
        async with self._connect(url, token) as client:
            return await self._on(client, tool, args)

    @staticmethod
    async def _on(client: Client, tool: str, args: dict) -> dict:
        result = await client.call_tool(tool, args)
        text = result.content[0].text if result.content else ""
        if result.is_error:
            # 'Error executing tool <name>: <code>: <message>' (see mcp_servers.common.call)
            _, _, rest = text.partition(": ")
            code, _, message = rest.partition(": ")
            raise ShopToolError(code or "tool_error", message)
        return json.loads(text)

    async def find_customer(self, call_id: str, phone: str) -> tuple[str, str] | None:
        r = await self._call(
            self.ro, self.tokens.issue(call_id, system=True), "find_customer_by_phone", {"phone": phone}
        )
        return (r["customer_id"], r["first_name"]) if r["found"] else None

    async def execute_proposal(self, call_id: str, customer_id: str, proposal_id: str, order_id: str) -> dict:
        token = self.tokens.issue(call_id, customer_id, write_orders=[order_id])
        return await self._call(
            self.rw, token, "execute_proposal", {"proposal_id": proposal_id, "confirmed": True}
        )

    async def create_ticket(self, call_id: str, customer_id: str | None, reason: str, summary: str) -> dict:
        token = self.tokens.issue(call_id, customer_id)
        return await self._call(self.rw, token, "create_ticket", {"reason_code": reason, "summary": summary})

    async def set_ticket_summary(self, call_id: str, ticket_id: str, summary: str) -> dict:
        token = self.tokens.issue(call_id, system=True)
        return await self._call(
            self.rw, token, "set_ticket_summary", {"ticket_id": ticket_id, "summary": summary}
        )

    async def record_call(self, state: CallState) -> None:
        await self._call(
            self.rw, self.tokens.issue(state.call_id, system=True), "record_call", state.record()
        )

    async def case_file(self, call_id: str, customer_id: str) -> dict:
        """The verified customer's orders, read once by code with their read token (change A, 2026-12-09):
        each order with its items, delivery, returns and refunds, what a delivered order's items allow
        (return windows), and the last scan of a parcel on its way. No LLM; the brain gets it every turn.
        Customer-written notes are left out (untrusted text: the specialists see them only on a lookup)."""
        async with self._connect(self.ro, self.tokens.issue(call_id, customer_id)) as client:
            listed = (await self._on(client, "list_my_orders", {}))["orders"][:10]
            capacity = asyncio.Semaphore(4)

            async def details(order_id: str) -> dict:
                async with capacity:
                    order = await self._on(client, "get_order", {"order_id": order_id})
                    order.pop("customer_note", None)
                    for item in order["items"]:
                        item.pop("product_id", None)
                    if order["status"] == "delivered":
                        policy = await self._on(client, "get_return_policy", {"order_id": order_id})
                        order["return_options"] = policy["items"]
                    if order["status"] in ("shipped", "out_for_delivery"):
                        tracking = await self._on(client, "track_delivery", {"order_id": order_id})
                        events = tracking.get("events", [])
                        order["last_scan"] = events[-1] if events else None
                    return order

            async with asyncio.TaskGroup() as group:
                reads = [group.create_task(details(row["order_id"])) for row in listed]
            orders = [read.result() for read in reads]
        return {"orders": orders}

    def brain_session(self, call_id: str, customer_id: str | None) -> ShopSession:
        """MCP clients for one `ask_brain`: the caller's read token only (decision 0003)."""
        token = self.tokens.issue(call_id, customer_id)
        urls = {"readonly": self.ro, "readwrite": self.rw}
        return ShopSession(lambda server: self._connect(urls[server], token))

    # --- refund workflow (system token, one per refund) -----------------------------------------------

    async def _system(self, refund_id: str, tool: str, args: dict) -> dict:
        return await self._call(self.rw, self.tokens.issue(f"refund-{refund_id}", system=True), tool, args)

    async def list_refunds(self, status: str = "pending_approval") -> list[dict]:
        return (await self._system("queue", "list_refunds", {"status": status}))["refunds"]

    async def decide_refund(self, refund_id: str, approve: bool, decided_by: str) -> dict:
        args = {"refund_id": refund_id, "approve": approve, "decided_by": decided_by}
        return await self._system(refund_id, "decide_refund", args)

    async def pay_refund(self, refund_id: str) -> dict:
        return await self._system(refund_id, "pay_refund", {"refund_id": refund_id})

    async def notify(self, refund_id: str, customer_id: str, title: str, body: str) -> dict:
        args = {"customer_id": customer_id, "title": title, "body": body}
        return await self._system(refund_id, "add_notification", args)

    # --- pages (system token) ----------------------------------------------------------------------

    async def _page(self, url: str, tool: str, args: dict) -> dict:
        return await self._call(url, self.tokens.issue("pages", system=True), tool, args)

    async def demo_customers(self) -> list[dict]:
        return (await self._page(self.ro, "demo_customers", {}))["customers"]

    async def list_tickets(self, status: str = "open") -> list[dict]:
        return (await self._page(self.rw, "list_tickets", {"status": status}))["tickets"]

    async def close_ticket(self, ticket_id: str) -> dict:
        return await self._page(self.rw, "close_ticket", {"ticket_id": ticket_id})

    async def inbox(self, customer_id: str) -> list[dict]:
        return (await self._page(self.rw, "list_notifications", {"customer_id": customer_id}))[
            "notifications"
        ]
