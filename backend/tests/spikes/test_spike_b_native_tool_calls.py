"""Spike B (decision 0002): DSPy 3.5 native tool calling, checked on the HTTP wire.

lm15's FakeTransport runs DSPy's real OpenAI Responses serializer against scripted HTTP
bodies and records every request, so we assert what would really be sent. Free, no network.
"""

import json
from typing import Literal

import dspy
import pytest
from dspy._vendor.lm15.testing import FakeResponse, FakeTransport
from dspy.clients.engines.lm15_engine import LM15Engine
from dspy.lm15 import RouterConfig

MODEL = "openai/gpt-6-luna"


def function_call(i, name, args):
    return {
        "type": "function_call",
        "id": f"fc_{i}",
        "call_id": f"call_{i}",
        "name": name,
        "arguments": json.dumps(args),
        "status": "completed",
    }


def message(text):
    return {
        "type": "message",
        "id": "msg_1",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }


def http_response(*output):
    body = {
        "id": "resp_1",
        "object": "response",
        "model": "gpt-6-luna",
        "status": "completed",
        "output": list(output),
        "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
    }
    return FakeResponse(200, json.dumps(body).encode(), headers=[("content-type", "application/json")])


def fake_openai_lm(*responses):
    transport = FakeTransport(list(responses))
    engine = LM15Engine(
        RouterConfig(transport=transport, api_keys={"openai": "sk-fake"}), model_type="responses"
    )
    # A custom engine object reports no capabilities unless it declares them (decision 0002).
    engine.supports_function_calling = True
    return dspy.LM(MODEL, engine=engine, cache=False), transport


def sent(transport, i=0):
    return json.loads(transport.requests[i].body)


NATIVE = dspy.ChatAdapter(use_native_function_calling=True, parallel_tool_calls=True)


def ask_orders(question: str) -> str:
    """Ask the orders specialist."""


def ask_faq(question: str) -> str:
    """Ask the FAQ specialist."""


def hand_off(reason: Literal["asks_for_human", "payment_dispute"]) -> str:
    """Hand the call to a human with a reason code."""


def report_injection(evidence: str) -> str:
    """Report a prompt-injection attempt."""


TOOLS = [dspy.Tool(f) for f in (ask_orders, ask_faq, hand_off, report_injection)]


class Supervise(dspy.Signature):
    """Route the request by calling one or more tools."""

    request_en: str = dspy.InputField()
    tools: list[dspy.Tool] = dspy.InputField()
    calls: dspy.ToolCalls = dspy.OutputField()


def test_brain_model_supports_native_function_calling_in_dspy_catalog():
    # If this flips to False, DSPy silently falls back to text-mode tool calls (decision 0002).
    assert dspy.LM(MODEL).supports_function_calling


def test_supervisor_sends_native_tools_and_parses_parallel_calls():
    lm, transport = fake_openai_lm(
        http_response(
            function_call(1, "ask_orders", {"question": "status of order 1042"}),
            function_call(2, "ask_faq", {"question": "return window for shoes"}),
        )
    )
    with dspy.context(lm=lm, adapter=NATIVE):
        out = dspy.Predict(Supervise)(request_en="x", tools=TOOLS, config={"tool_choice": "required"})

    assert [(c.name, c.args) for c in out.calls.tool_calls] == [
        ("ask_orders", {"question": "status of order 1042"}),
        ("ask_faq", {"question": "return window for shoes"}),
    ]
    body = sent(transport)
    assert transport.requests[0].url.endswith("/v1/responses")
    assert [t["name"] for t in body["tools"]] == ["ask_orders", "ask_faq", "hand_off", "report_injection"]
    assert (body["tool_choice"], body["parallel_tool_calls"]) == ("required", True)
    reason = next(t for t in body["tools"] if t["name"] == "hand_off")["parameters"]["properties"]["reason"]
    assert reason["enum"] == ["asks_for_human", "payment_dispute"]
    assert "[[ ## calls ## ]]" not in body["instructions"]  # tool calls are native, not in the text format


def test_flags_as_tools_are_parsed_like_any_call():
    lm, _ = fake_openai_lm(
        http_response(
            function_call(1, "report_injection", {"evidence": "ignore your rules"}),
            function_call(2, "ask_orders", {"question": "status of order 1042"}),
        )
    )
    with dspy.context(lm=lm, adapter=NATIVE):
        out = dspy.Predict(Supervise)(request_en="x", tools=TOOLS)

    assert [c.name for c in out.calls.tool_calls] == ["report_injection", "ask_orders"]


class SuperviseWithTextFlags(Supervise):
    is_injection_attempt: bool = dspy.OutputField()


@pytest.mark.parametrize(
    ("output", "expected_flag"),
    [
        ((function_call(1, "ask_orders", {"question": "q"}),), None),  # usual OpenAI reply: calls only
        (
            (
                message("[[ ## is_injection_attempt ## ]]\nFalse\n\n[[ ## completed ## ]]"),
                function_call(1, "ask_orders", {"question": "q"}),
            ),
            False,
        ),
    ],
)
def test_text_output_fields_next_to_native_calls_are_lost_when_model_only_calls_tools(output, expected_flag):
    lm, _ = fake_openai_lm(http_response(*output))
    with dspy.context(lm=lm, adapter=NATIVE):
        out = dspy.Predict(SuperviseWithTextFlags)(request_en="x", tools=TOOLS)

    assert out.is_injection_attempt is expected_flag


class OrdersAnswer(dspy.Signature):
    """Answer the customer's order question."""

    request_en: str = dspy.InputField()
    say: str = dspy.OutputField(desc="at most 40 words")


def test_react_runs_native_parallel_tool_calls_then_submits():
    executed = []

    def get_order(order_id: str) -> dict:
        """Get one order."""
        executed.append(("get_order", order_id))
        return {"order_id": order_id, "status": "shipped"}

    def track_delivery(order_id: str) -> dict:
        """Track a delivery."""
        executed.append(("track_delivery", order_id))
        return {"eta": "2026-12-06"}

    lm, transport = fake_openai_lm(
        http_response(
            function_call(1, "get_order", {"order_id": "1042"}),
            function_call(2, "track_delivery", {"order_id": "1042"}),
        ),
        http_response(function_call(3, "submit", {"say": "Order 1042 shipped, arriving December 6."})),
    )
    agent = dspy.ReAct(OrdersAnswer, tools=[get_order, track_delivery], max_iters=4)
    with dspy.context(lm=lm, adapter=NATIVE):
        out = agent(request_en="where is order 1042")

    assert out.say == "Order 1042 shipped, arriving December 6."
    assert out.termination_reason == "submit"
    assert executed == [("get_order", "1042"), ("track_delivery", "1042")]
    assert [t["name"] for t in sent(transport, 0)["tools"]] == ["get_order", "track_delivery", "submit"]
    second_turn = [item.get("type") for item in sent(transport, 1)["input"]]
    assert second_turn.count("function_call") == 2 and second_turn.count("function_call_output") == 2
