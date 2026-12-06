"""Demo page API (plan 7.3): who to call as, and that customer's inbox (the SMS/app messages the shop sent).

shortcut: no auth: it shows fake seed data on a local-only v1 (ARCHITECTURE §8); put it behind a login
or turn it off before anything holds real customers.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Path, Request

router = APIRouter(prefix="/api/demo")
CustomerId = Annotated[str, Path(pattern=r"^C[0-9]{3,6}$")]


@router.get("/customers")
async def demo_customers(request: Request) -> dict:
    return {"customers": await request.app.state.gateway.demo_customers()}


@router.get("/customers/{customer_id}/inbox")
async def inbox(customer_id: CustomerId, request: Request) -> dict:
    return {"notifications": await request.app.state.gateway.inbox(customer_id)}
