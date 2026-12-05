"""Manager API (plan 3.5): the refund approval queue. A decision resumes the durable refund workflow.
The /manager page comes in Phase 7. Admin token only; v1 is local-only (ARCHITECTURE §8)."""

from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request
from pydantic import BaseModel

from shopeasy.config import settings
from shopeasy.core.gateway import ShopToolError
from shopeasy.core.refunds import RefundNotWaiting


def require_admin(authorization: Annotated[str, Header()] = "") -> None:
    token = settings.admin_token
    if not token or not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "admin token required")


router = APIRouter(prefix="/api/manager", dependencies=[Depends(require_admin)])
RefundId = Annotated[str, Path(pattern=r"^RF-[0-9A-Za-z-]{1,24}$")]  # RF-1A2B3C4D, seed: RF-100012-1


class Decision(BaseModel):
    approve: bool


@router.get("/refunds")
async def pending_refunds(request: Request) -> dict:
    return {"refunds": await request.app.state.gateway.list_refunds("pending_approval")}


@router.post("/refunds/{refund_id}/decision")
async def decide_refund(refund_id: RefundId, decision: Decision, request: Request) -> dict:
    try:
        refund = await request.app.state.refunds.decide(refund_id, decision.approve, "manager")
    except RefundNotWaiting as e:
        raise HTTPException(409, str(e)) from e
    except ShopToolError as e:
        raise HTTPException(404 if e.code == "refund_not_found" else 409, e.code) from e
    return {"refund": refund}
