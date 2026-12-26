"""mcp-readwrite: proposals, their execution, tickets and notifications. Internal network only.

    uvicorn --factory shopeasy.mcp_servers.readwrite.server:create_app --port 8002

Specialists only create proposals. `execute_proposal` is for the backend's `confirm_action`
(customer's explicit yes + order number as second factor in the token); `add_notification`
needs the system scope. Both are enforced here, whatever client calls them.
"""

from __future__ import annotations

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from starlette.applications import Starlette

from shopeasy.config import load_settings
from shopeasy.core.tokens import TokenService
from shopeasy.mcp_servers.common import build_server, call, http_app, open_shop, token_service
from shopeasy.shop.rules import HandoffReason, RefundMethod, ReturnReason
from shopeasy.shop.service import Shop

OrderId = Annotated[str, Field(description="Order number, e.g. SE-100042.")]
ProposalId = Annotated[str, Field(description="Proposal id returned by a propose_* tool, e.g. PR-1A2B3C4D.")]
RefundId = Annotated[str, Field(description="Refund id, e.g. RF-1A2B3C4D.")]
Iban = Annotated[str | None, Field(description="Customer's 24-digit RIB or IBAN; only for bank_transfer.")]


def create_server(shop: Shop, tokens: TokenService) -> MCPServer:
    mcp = build_server(
        "shopeasy-readwrite",
        "ShopEasy actions. propose_* tools only prepare an action; nothing changes until the customer "
        "explicitly confirms it and it is executed.",
        tokens,
    )

    @mcp.tool()
    async def propose_cancellation(order_id: OrderId) -> dict:
        """Prepare cancelling an order that is not shipped yet. Nothing changes until the customer confirms.
        For a card payment the proposal includes a refund that needs human approval."""
        return call(shop.propose_cancellation, order_id)

    @mcp.tool()
    async def propose_return(
        order_id: OrderId,
        order_item_id: Annotated[str, Field(description="Item to return, from get_order, e.g. SE-100042-1.")],
        reason: ReturnReason,
        unused_with_packaging: Annotated[
            bool,
            Field(
                description="Customer says the item is unused, in its box. Not checked for a defective item: pass false."
            ),
        ],
        opened: Annotated[
            bool,
            Field(
                description="Customer says a beauty or hygiene product was opened. Not checked if defective."
            ),
        ],
        refund_method: Annotated[
            RefundMethod | None,
            Field(description="Card orders: card. Cash on delivery: store_credit or bank_transfer (ask)."),
        ] = None,
        iban: Iban = None,
    ) -> dict:
        """Prepare returning one item, checked against the return policy: courier pickup at the customer's
        address, the fee, and the refund after inspection. Nothing changes until the customer confirms."""
        return call(
            shop.propose_return,
            order_id,
            order_item_id,
            reason,
            unused_with_packaging,
            opened,
            refund_method,
            iban,
        )

    @mcp.tool()
    async def propose_refund(
        order_id: OrderId,
        method: RefundMethod,
        reason: Annotated[str, Field(description="Short reason, for the staff who approve refunds.")],
        amount_dh: Annotated[
            int | None, Field(description="Amount in DH; default: all that is left.", gt=0)
        ] = None,
        iban: Iban = None,
    ) -> dict:
        """Prepare a refund on a paid order, checked against what was already refunded. Every refund needs
        human approval after the customer confirms: never promise the outcome."""
        return call(shop.propose_refund, order_id, method, reason, amount_dh, iban)

    @mcp.tool()
    async def get_proposal(proposal_id: ProposalId) -> dict:
        """Get a proposal made in this call and its status."""
        return call(shop.get_proposal, proposal_id)

    @mcp.tool()
    async def execute_proposal(
        proposal_id: ProposalId,
        confirmed: Annotated[bool, Field(description="True only after the customer's explicit yes.")],
    ) -> dict:
        """Execute a proposal from this call after the customer's explicit confirmation. Needs the order
        number as second factor (write scope for that order)."""
        return call(shop.execute_proposal, proposal_id, confirmed)

    @mcp.tool()
    async def create_ticket(
        reason_code: HandoffReason,
        summary: Annotated[str, Field(description="What the customer needs, for the staff (FR or EN).")],
    ) -> dict:
        """Create a ticket for a person to call the customer back (handoff)."""
        return call(shop.create_ticket, reason_code, summary)

    @mcp.tool()
    async def set_ticket_summary(ticket_id: str, summary: str) -> dict:
        """System only: replace the summary of a ticket from the token's call (after-call staff note)."""
        return call(shop.set_ticket_summary, ticket_id, summary)

    @mcp.tool()
    async def add_notification(
        customer_id: Annotated[str, Field(description="Customer id, e.g. C001.")],
        title: str,
        body: str,
    ) -> dict:
        """System only: add a message to a customer's inbox."""
        return call(shop.add_notification, customer_id, title, body)

    @mcp.tool()
    async def record_call(
        started_at: str,
        ended_at: str | None = None,
        customer_id: str | None = None,
        language: str | None = None,
        outcome: str | None = None,
    ) -> dict:
        """System only: create or update the record of the token's call."""
        return call(shop.record_call, started_at, ended_at, customer_id, language, outcome)

    @mcp.tool()
    async def list_refunds(status: str = "pending_approval") -> dict:
        """System only: refunds with this status (the manager's approval queue)."""
        return {"refunds": call(shop.list_refunds, status)}

    @mcp.tool()
    async def list_tickets(status: str = "open") -> dict:
        """System only: handoff tickets with this status, newest first (the manager page)."""
        return {"tickets": call(shop.list_tickets, status)}

    @mcp.tool()
    async def close_ticket(ticket_id: str) -> dict:
        """System only: a person called the customer back (the manager page)."""
        return call(shop.close_ticket, ticket_id)

    @mcp.tool()
    async def list_notifications(
        customer_id: Annotated[str, Field(description="Customer id, e.g. C001.")],
    ) -> dict:
        """System only: a customer's inbox, newest first (the demo page)."""
        return {"notifications": call(shop.list_notifications, customer_id)}

    @mcp.tool()
    async def decide_refund(refund_id: RefundId, approve: bool, decided_by: str) -> dict:
        """System only: record the manager's decision on a pending refund."""
        return call(shop.decide_refund, refund_id, approve, decided_by)

    @mcp.tool()
    async def pay_refund(refund_id: RefundId) -> dict:
        """System only: execute an approved refund (fake payment)."""
        return call(shop.pay_refund, refund_id)

    return mcp


def create_app() -> Starlette:
    settings = load_settings()
    return http_app(create_server(open_shop(settings), token_service(settings)), settings.mcp_allowed_hosts)
