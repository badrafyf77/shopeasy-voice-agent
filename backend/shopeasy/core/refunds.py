"""Durable refund workflow (ARCHITECTURE §2): LangGraph + SQLite checkpointer, no LLM.

    wait (interrupt until a manager decides) → decide → pay (if approved, fake payment) → notify

A refund the customer confirmed waits on disk, so it survives restarts; the manager's decision resumes
it. The shop's refund status (pending_approval → approved/rejected → paid) is what the Returns & Refunds
specialist reads through `get_order`. One thread per refund (thread id = refund id).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from shopeasy.core.gateway import ShopGateway

METHOD = {
    "card": "to your card",
    "store_credit": "as store credit, available now",
    "bank_transfer": "by bank transfer, arriving in 5 to 7 days",
}


class RefundState(TypedDict, total=False):
    refund_id: str
    approve: bool
    decided_by: str
    refund: dict


class RefundNotWaiting(Exception):
    pass


def notification(refund: dict) -> tuple[str, str]:
    what = f"Your refund of {refund['amount_dh']} DH for order {refund['order_id']}"
    if refund["status"] == "rejected":
        return "Refund not approved", f"{what} was not approved. Call us if you have questions."
    return "Refund approved", f"{what} was approved and paid {METHOD[refund['method']]}."


class RefundWorkflow:
    def __init__(self, gateway: ShopGateway, checkpointer):
        self.gateway, self.checkpointer = gateway, checkpointer

    def _graph(self):
        async def wait(state: RefundState) -> dict:
            decision = interrupt({"refund_id": state["refund_id"]})
            return {"approve": bool(decision["approve"]), "decided_by": str(decision["by"])}

        async def decide(state: RefundState) -> dict:
            return {
                "refund": await self.gateway.decide_refund(
                    state["refund_id"], state["approve"], state["decided_by"]
                )
            }

        async def pay(state: RefundState) -> dict:
            return {"refund": await self.gateway.pay_refund(state["refund_id"])}

        async def notify(state: RefundState) -> dict:
            refund = state["refund"]
            title, body = notification(refund)
            await self.gateway.notify(refund["refund_id"], refund["customer_id"], title, body)
            return {}

        g = StateGraph(RefundState)
        for name, node in (("wait", wait), ("decide", decide), ("pay", pay), ("notify", notify)):
            g.add_node(name, node)
        g.add_edge(START, "wait")
        g.add_edge("wait", "decide")
        g.add_conditional_edges("decide", lambda s: "pay" if s["approve"] else "notify", ["pay", "notify"])
        g.add_edge("pay", "notify")
        g.add_edge("notify", END)
        return g.compile(checkpointer=self.checkpointer)

    @staticmethod
    def _config(refund_id: str) -> dict:
        return {"configurable": {"thread_id": refund_id.strip().upper()}}

    async def start(self, refund_id: str) -> None:
        """Called after the customer confirmed an action that created a refund: wait for approval."""
        await self._graph().ainvoke({"refund_id": refund_id.strip().upper()}, self._config(refund_id))

    async def waiting(self, refund_id: str) -> bool:
        return "wait" in (await self._graph().aget_state(self._config(refund_id))).next

    async def decide(self, refund_id: str, approve: bool, by: str) -> dict:
        graph, config = self._graph(), self._config(refund_id)
        state = await graph.aget_state(config)
        if not state.values:  # a refund from before the workflow existed (e.g. seed data): start it now
            await self.start(refund_id)
            state = await graph.aget_state(config)
        if "wait" in state.next:
            out = await graph.ainvoke(Command(resume={"approve": approve, "by": by}), config)
        elif state.next and state.values["approve"] == approve:
            # The decision was saved, then a step failed (the shop was unreachable): finish the same decision.
            # shortcut: only a click finishes it; run this at startup too if refunds are left unfinished.
            out = await graph.ainvoke(None, config)
        else:
            raise RefundNotWaiting(f"refund {refund_id} is not waiting for a decision")
        return out["refund"]


@asynccontextmanager
async def open_refund_workflow(gateway: ShopGateway, path: Path) -> AsyncIterator[RefundWorkflow]:
    path.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(path)) as saver:
        yield RefundWorkflow(gateway, saver)
