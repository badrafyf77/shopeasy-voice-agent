"""Spike A (decision 0001): a LangGraph graph with async nodes inside a dspy.Module.

Kept as a regression test: if a DSPy or LangGraph upgrade breaks these assumptions, CI fails.
Free: DummyLM only.
"""

import asyncio
import operator
from typing import Annotated, Literal, TypedDict

import dspy
import mlflow
import pytest
from dspy.utils import DummyLM
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send


class Route(dspy.Signature):
    """Pick the specialists for the request."""

    request_en: str = dspy.InputField()
    specialists: list[Literal["orders", "faq"]] = dspy.OutputField()


class Answer(dspy.Signature):
    """Answer the request."""

    request_en: str = dspy.InputField()
    say: str = dspy.OutputField()


class State(TypedDict):
    request_en: str
    specialists: list[str]
    answers: Annotated[list[str], operator.add]


class Brain(dspy.Module):
    def __init__(self):
        super().__init__()
        self.supervisor = dspy.Predict(Route)
        self.orders = dspy.Predict(Answer)
        self.faq = dspy.Predict(Answer)

    def _build_graph(self):
        # Built per call (~1 ms), never stored on the module: optimizers deepcopy the module,
        # and a deep-copied compiled graph breaks (decision 0001).
        async def supervise(state):
            pred = await self.supervisor.acall(request_en=state["request_en"])
            return {"specialists": pred.specialists}

        def fan_out(state):
            return [Send(name, {"request_en": state["request_en"]}) for name in state["specialists"]]

        async def orders(state):
            await asyncio.sleep(0.01)  # finish after faq: proves real concurrency
            return {"answers": [(await self.orders.acall(request_en="ORDERS: " + state["request_en"])).say]}

        async def faq(state):
            return {"answers": [(await self.faq.acall(request_en="FAQ: " + state["request_en"])).say]}

        g = StateGraph(State)
        g.add_node("supervise", supervise)
        g.add_node("orders", orders)
        g.add_node("faq", faq)
        g.add_edge(START, "supervise")
        g.add_conditional_edges("supervise", fan_out, ["orders", "faq"])
        g.add_edge("orders", END)
        g.add_edge("faq", END)
        return g.compile()

    async def aforward(self, request_en):
        out = await self._build_graph().ainvoke({"request_en": request_en, "specialists": [], "answers": []})
        return dspy.Prediction(specialists=out["specialists"], say=" | ".join(sorted(out["answers"])))

    def forward(self, request_en):  # sync path used by optimizers and dspy.Evaluate
        return asyncio.run(self.aforward(request_en))


FAKE_LM = DummyLM(
    {
        "ORDERS:": {"say": "orders-answer"},
        "FAQ:": {"say": "faq-answer"},
        "order": {"specialists": ["orders", "faq"]},
    }
)


@pytest.fixture(autouse=True)
def fake_lm(request):
    if request.node.name.startswith("test_mlflow"):
        yield  # autolog must be enabled before entering dspy.context (decision 0001)
        return
    with dspy.context(lm=FAKE_LM):
        yield


def _names(module, trace):
    by_id = {id(p): n for n, p in module.named_predictors()}
    return [by_id.get(id(pred)) for pred, _, _ in trace]


def test_predictors_inside_graph_nodes_are_visible():
    assert [n for n, _ in Brain().named_predictors()] == ["supervisor", "orders", "faq"]


async def test_traces_are_captured_inside_parallel_async_nodes():
    brain = Brain()
    with dspy.context(trace=[]):
        out = await brain.acall(request_en="where is my order")
        names = _names(brain, dspy.settings.trace)

    assert out.say == "faq-answer | orders-answer"
    assert names[0] == "supervisor" and sorted(names[1:]) == ["faq", "orders"]


def test_compile_updates_the_predictors_the_graph_uses(tmp_path):
    trainset = [
        dspy.Example(request_en=f"where is my order {i}", say="faq-answer | orders-answer").with_inputs(
            "request_en"
        )
        for i in range(3)
    ]
    student = Brain()
    compiled = dspy.BootstrapFewShot(
        metric=lambda ex, pred, trace=None: pred.say == ex.say,
        max_bootstrapped_demos=2,
        max_labeled_demos=0,
    ).compile(student, trainset=trainset)

    assert {n: len(p.demos) for n, p in compiled.named_predictors()} == {
        "supervisor": 2,
        "orders": 2,
        "faq": 2,
    }

    with dspy.context(trace=[]):
        compiled(request_en="where is my order 9")
        used = {id(pred) for pred, _, _ in dspy.settings.trace}
    assert all(id(p) in used for _, p in compiled.named_predictors())
    assert not any(id(p) in used for _, p in student.named_predictors())

    compiled.save(tmp_path / "brain.json")
    reloaded = Brain()
    reloaded.load(tmp_path / "brain.json")
    assert all(len(p.demos) == 2 for _, p in reloaded.named_predictors())


async def test_mlflow_autolog_puts_graph_and_dspy_spans_in_one_trace(tmp_path):
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path}/mlflow.db")
    mlflow.set_experiment("spike-a")
    mlflow.dspy.autolog()
    mlflow.langchain.autolog()
    try:
        with dspy.context(lm=FAKE_LM):
            await Brain().acall(request_en="where is my order")
        mlflow.flush_trace_async_logging()
        traces = mlflow.search_traces(return_type="list")
    finally:
        mlflow.dspy.autolog(disable=True)
        mlflow.langchain.autolog(disable=True)

    assert len(traces) == 1
    names = [s.name for s in traces[0].data.spans]
    assert {"LangGraph", "supervise", "orders", "faq"} <= set(names)
    assert names.count("Predict.forward") == 3
