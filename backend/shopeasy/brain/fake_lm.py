"""A free, scripted stand-in for OpenAI: DSPy's real Responses-API serializer runs, and a Python
function answers each request from its content (parallel specialists make request order random).

Used by the tests and the text CLI's fake mode. Built on lm15's FakeTransport (an internal DSPy path:
see decision 0002's caveat).
"""

from __future__ import annotations

import asyncio
import itertools
import json
import threading
from collections.abc import Callable

import dspy
from dspy._vendor.lm15.testing import FakeResponse, FakeTransport
from dspy.clients.engines.lm15_engine import LM15Engine
from dspy.lm15 import RouterConfig

Respond = Callable[[dict], list[dict]]  # request body → output items

_ids = itertools.count(1)


def function_call(name: str, args: dict) -> dict:
    i = next(_ids)
    return {
        "type": "function_call",
        "id": f"fc_{i}",
        "call_id": f"call_{i}",
        "name": name,
        "arguments": json.dumps(args),
        "status": "completed",
    }


def message(text: str) -> dict:
    return {
        "type": "message",
        "id": f"msg_{next(_ids)}",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }


def tool_names(body: dict) -> set[str]:
    return {t["name"] for t in body.get("tools", [])}


def tool_outputs(body: dict) -> list[str]:
    """Results of the tool calls made so far in this agent's conversation, oldest first."""
    return [i["output"] for i in body.get("input", []) if i.get("type") == "function_call_output"]


def user_text(body: dict) -> str:
    return json.dumps(body.get("input", []))


class ScriptedTransport(FakeTransport):
    def __init__(self, respond: Respond):
        super().__init__()
        self.respond, self.bodies, self._lock = respond, [], threading.Lock()

    def stream(self, request) -> FakeResponse:
        body = json.loads(request.body)
        with self._lock:
            self.requests.append(request)
            self.bodies.append(body)
        output = self.respond(body)
        submit = next((tool for tool in body.get("tools", []) if tool["name"] == "submit"), {})
        fields = (submit.get("parameters") or {}).get("properties", {})
        if "offer_delivery_callback" in fields:
            for row in output:
                if row.get("name") == "submit":
                    args = json.loads(row["arguments"])
                    args.setdefault("offer_delivery_callback", False)
                    if "brief_order_id" in fields:
                        args.setdefault("brief_order_id", "")
                    row["arguments"] = json.dumps(args)
        out = {
            "id": f"resp_{next(_ids)}",
            "object": "response",
            "model": body.get("model", "fake"),
            "status": "completed",
            "output": output,
            "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
        }
        return FakeResponse(200, json.dumps(out).encode())


class _ThreadedEngine:
    """Async engine for `acall`: the sync fake engine in a worker thread (real concurrency)."""

    supports_function_calling = True

    def __init__(self, engine: LM15Engine):
        self.engine = engine

    async def complete(self, request):
        return await asyncio.to_thread(self.engine.complete, request)


def scripted_lm(respond: Respond, model: str = "openai/gpt-6-luna") -> tuple[dspy.LM, ScriptedTransport]:
    transport = ScriptedTransport(respond)
    engine = LM15Engine(
        RouterConfig(transport=transport, api_keys={"openai": "sk-fake"}), model_type="responses"
    )
    engine.supports_function_calling = True  # a custom engine declares nothing by itself (decision 0002)
    return dspy.LM(model, engine=engine, async_engine=_ThreadedEngine(engine), cache=False), transport


# --- the CLI's fake mode: a deliberately dumb brain to show the plumbing for free --------------------


def demo_respond(body: dict) -> list[dict]:
    """Not a model: keyword routing, first tool, then submit the first result. Plumbing demo only."""
    names, outputs = tool_names(body), tool_outputs(body)
    text = user_text(body).lower()
    if "summary_fr" in json.dumps(body):  # the after-call staff note
        return [message("[[ ## summary_en ## ]]\n(fake) The customer needs a call back.\n\n"
                        "[[ ## summary_fr ## ]]\n(fake) Le client doit être rappelé.\n\n[[ ## completed ## ]]")]  # fmt: skip
    if "[[ ## confirmed ## ]]" in json.dumps(body):  # the confirmation check
        return [message("[[ ## confirmed ## ]]\nTrue\n\n[[ ## completed ## ]]")]
    if "ask_orders" in names:  # supervisor: route on the request only
        text = text.split("[[ ## request_en ## ]]")[-1].split("[[ ##")[0]
        tool = next(
            (t for k, t in (("order", "ask_orders"), ("return", "ask_returns_refunds"),
                            ("refund", "ask_returns_refunds"), ("price", "ask_catalog"),
                            ("looking for", "ask_catalog")) if k in text),
            "ask_faq",
        )  # fmt: skip
        return [function_call(tool, {"question": "the customer's request"})]
    first = {"list_my_orders": {}, "search_faq": {"query": "delivery"}, "search_products": {"query": "shoes"},
             "get_return_policy": {}}  # fmt: skip
    if not outputs:
        tool = next(t for t in first if t in names)
        return [function_call(tool, first[tool])]
    if "ok_to_offer" in text:
        return [message("[[ ## plan ## ]]\nfake\n\n[[ ## ok_to_offer ## ]]\nTrue\n\n"
                        "[[ ## customer_explanation ## ]]\n\n\n[[ ## completed ## ]]")]  # fmt: skip
    say = f"(fake brain) The shop answered: {outputs[-1][:160]}"
    return [function_call("submit", {"say": say, "facts": [], "brief": []})]
