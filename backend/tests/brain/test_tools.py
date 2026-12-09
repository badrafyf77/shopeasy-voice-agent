import pytest
from shopeasy.brain.brain import ShopBrain
from shopeasy.brain.tools import LOADOUTS, SERVER_OF
from shopeasy.config import load_limits
from shopeasy.core.limits import Limits

from tests.mcp_harness import connected, harness_gateway


async def test_brain_tool_definitions_match_what_the_servers_send(apps, tokens):
    brain = ShopBrain(Limits.from_config(load_limits()))
    wire = {}
    for app, host in (("ro", "mcp-readonly"), ("rw", "mcp-readwrite")):
        async with connected(apps[app], tokens.issue("call-1"), host) as c:
            wire |= {t.name: t for t in (await c.list_tools()).tools}
    for specialist, names in LOADOUTS.items():
        tools = getattr(brain, specialist).tools
        assert set(tools) == {*names, "submit"}
        for name in names:
            assert tools[name].desc == wire[name].description
            assert set(tools[name].args) == set(wire[name].input_schema["properties"])
    assert SERVER_OF["propose_refund"] == "readwrite" and SERVER_OF["search_faq"] == "readonly"


async def test_specialists_only_reach_their_loadout_and_never_write(apps, tokens):
    async with harness_gateway(apps, tokens).brain_session("call-1", "C003") as session:
        with pytest.raises(PermissionError):
            await session.call("faq", "list_my_orders", {})
        with pytest.raises(PermissionError):  # not in any loadout: only confirm_action executes
            await session.call("orders", "execute_proposal", {"proposal_id": "PR-1", "confirmed": True})
        with pytest.raises(RuntimeError, match="order_not_found"):  # tool errors become exceptions
            await session.call("orders", "get_order", {"order_id": "SE-999999"})


async def test_the_log_keeps_each_tool_output_whole(apps, tokens):
    """The judges read tool outputs from this log: a cut output (2,000 chars, before 2026-12-09) made them fail
    a right search_docs answer whose passage came after the first two (help-en-01)."""
    async with harness_gateway(apps, tokens).brain_session("call-1", "C018") as session:  # 9 orders
        out = await session.call("orders", "list_my_orders", {})
        assert len(out) > 2000 and session.log[-1]["output"] == out
