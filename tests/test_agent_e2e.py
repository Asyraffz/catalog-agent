"""End-to-end through the real create_agent graph, with a scripted model in
place of the LLM. Exercises tool wiring, InjectedState, Commands, reducers
(including parallel writes in one step) and the middleware - no API key.

Skipped automatically if langchain is not installed.
"""

import asyncio
import json

import pytest

pytest.importorskip("langchain.agents")

from langchain_core.language_models.fake_chat_models import (  # noqa: E402
    FakeMessagesListChatModel,
)
from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402

from app.agent import build_agent  # noqa: E402


class ScriptedModel(FakeMessagesListChatModel):
    """Replays a fixed list of AIMessages; records the system prompt it saw."""

    seen_system_prompts: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *a, **kw):
        if messages and messages[0].type == "system":
            ScriptedModel.seen_system_prompts.append(messages[0].content)
        return super()._generate(messages, *a, **kw)


def call(name, args, cid):
    return {"name": name, "args": args, "id": cid, "type": "tool_call"}


def run(script, turns):
    agent = build_agent(model=ScriptedModel(responses=script))
    cfg = {"configurable": {"thread_id": "t"}}

    async def go():
        out = None
        for t in turns:
            out = await agent.ainvoke({"messages": [HumanMessage(t)]}, cfg)
        return out

    return asyncio.run(go())


def tool_payloads(state, name):
    return [json.loads(m.content) if isinstance(m.content, str) and m.content.startswith("{")
            else m.content for m in state["messages"]
            if m.type == "tool" and m.name == name]


def test_clarification_then_pick():
    ScriptedModel.seen_system_prompts = []
    script = [
        AIMessage("", tool_calls=[call("search_products", {"query": "cable gland pg16"}, "1")]),
        AIMessage("I found 2 products... Which one do you mean?"),
        AIMessage("", tool_calls=[call("get_product_details", {"product_id": "P-0018"}, "2")]),
        AIMessage("Brass cable gland PG16, MYR 1.55."),
    ]
    st = run(script, ["cable gland pg16", "the brass one"])
    assert tool_payloads(st, "search_products")[0]["status"] == "needs_clarification"
    assert st["selected_product"]["id"] == "P-0018"
    # middleware injected the pending-clarification rule on the 2nd model call
    assert "CLARIFICATION PENDING" in ScriptedModel.seen_system_prompts[1]


def test_batch_parallel_writes_merge():
    script = [
        AIMessage("", tool_calls=[
            call("search_products", {"query": "FST-HB-M12X50"}, "a"),
            call("search_products", {"query": "FST-HN-M12"}, "b"),   # 2 writes to selected_product
        ]),
        AIMessage("", tool_calls=[
            call("add_to_shortlist", {"product_id": "P-0001", "quantity": 5}, "c"),
            call("add_to_shortlist", {"product_id": "P-0004", "quantity": 3}, "d"),
            call("add_to_shortlist", {"product_id": "P-0001", "quantity": 2}, "e"),
        ]),
        AIMessage("Added."),
        AIMessage("", tool_calls=[call("view_shortlist", {}, "f")]),
        AIMessage("Here is your list."),
    ]
    st = run(script, ["add 5 FST-HB-M12X50 and 3 FST-HN-M12, plus 2 more bolts", "show list"])
    assert [(i["id"], i["quantity"]) for i in st["shortlist"]] == [("P-0001", 7), ("P-0004", 3)]


def test_errors_are_tool_results_not_crashes():
    script = [
        AIMessage("", tool_calls=[call("add_to_shortlist", {"product_id": "P-0009", "quantity": 2}, "1")]),
        AIMessage("", tool_calls=[call("get_product_details", {"product_id": "P-9999"}, "2")]),
        AIMessage("", tool_calls=[call("search_products", {"query": "FST-HB-M16X80"}, "3")]),
        AIMessage("", tool_calls=[call("add_to_shortlist", {"product_id": "P-0009", "quantity": -4}, "4")]),
        AIMessage("Please give a quantity of 1 or more."),
    ]
    st = run(script, ["add 2 of P-0009"])
    errs = [m for m in st["messages"] if m.type == "tool" and m.status == "error"]
    assert [json.loads(m.content)["error"] for m in errs] == [
        "unverified_product_id", "product_not_found", "invalid_quantity"]
    assert not st.get("shortlist")
