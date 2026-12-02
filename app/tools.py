"""LangChain tools. Thin wrappers: logic lives in app/services/operations.py.

Tools that change state return a LangGraph Command carrying the state update
and the ToolMessage. Read-only tools return Dict[str, Any].
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Dict, Optional

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command

from app.services import operations as ops
from app.services.payload import MAX_CHARS, size


def _command(name: str, payload: Dict[str, Any], update: Dict[str, Any],
             tool_call_id: str) -> Command:
    assert size(payload) <= MAX_CHARS, f"tool result {size(payload)} chars"
    msg = ToolMessage(
        content=json.dumps(payload, ensure_ascii=False, default=str),
        tool_call_id=tool_call_id,
        name=name,
        status="error" if payload.get("status") == "error" else "success",
    )
    return Command(update={**update, "messages": [msg]})


@tool
async def search_products(
    query: str,
    tool_call_id: Annotated[str, InjectedToolCallId],
    category: Optional[str] = None,
) -> Command:
    """Search the product catalog by name, description, trade term or SKU code.

    Returns status "selected" (one confident match, already selected),
    "needs_clarification" (a question plus up to 5 options - show them, ask the
    question, nothing else) or "no_results" (with suggestions).
    `category` optionally restricts the search to one catalog category.
    """
    payload, update = await ops.search_products(query, category)
    return _command("search_products", payload, update, tool_call_id)


@tool
def get_product_details(
    product_id: str,
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """Get full details for one product by its id (e.g. "P-0018"), and mark it
    as the selected product. Use after the user picks a clarification option."""
    payload, update = ops.get_product_details(product_id)
    return _command("get_product_details", payload, update, tool_call_id)


@tool
def add_to_shortlist(
    product_id: str,
    quantity: float,
    state: Annotated[dict, InjectedState],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """Add a product to the user's shortlist. quantity is a whole number >= 1.
    Adding a product already on the shortlist increases its quantity.
    product_id MUST be an id returned by search_products or get_product_details
    in this conversation. For several products in one request, call this tool
    once per product in the same turn."""
    payload, update = ops.add_to_shortlist(product_id, quantity, state)
    return _command("add_to_shortlist", payload, update, tool_call_id)


@tool
def view_shortlist(state: Annotated[dict, InjectedState]) -> Dict[str, Any]:
    """Show the current shortlist with merged quantities, line totals and subtotal."""
    return ops.view_shortlist(state)


@tool
def set_shortlist_quantity(
    product_id: str,
    quantity: float,
    state: Annotated[dict, InjectedState],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """Set (not add to) the quantity of a shortlist line. quantity 0 removes it."""
    payload, update = ops.set_shortlist_quantity(product_id, quantity, state)
    return _command("set_shortlist_quantity", payload, update, tool_call_id)


@tool
def clear_shortlist(tool_call_id: Annotated[str, InjectedToolCallId]) -> Command:
    """Remove everything from the shortlist. Only when the user explicitly asks."""
    payload, update = ops.clear_shortlist()
    return _command("clear_shortlist", payload, update, tool_call_id)


TOOLS = [
    search_products,
    get_product_details,
    add_to_shortlist,
    view_shortlist,
    set_shortlist_quantity,
    clear_shortlist,
]
