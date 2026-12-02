"""Agent state.

Extends LangChain's AgentState (which already provides
`messages: Annotated[list, add_messages]`) with the fields from the brief,
plus one provenance field.
"""

from __future__ import annotations

from typing import Annotated, Any, Dict, List, Optional

from langchain.agents import AgentState as _BaseAgentState
from typing_extensions import NotRequired

from app.reducers import add_shortlist_items, last_value, union_ids


class AgentState(_BaseAgentState):
    # Last product the user and agent settled on (auto-selected or picked).
    # last_value reducer: parallel searches in one step must not raise.
    selected_product: NotRequired[Annotated[Optional[Dict[str, Any]], last_value]]

    # Append / sum-by-id / replace-signal. See app/reducers.py.
    shortlist: NotRequired[Annotated[Optional[List[Dict[str, Any]]], add_shortlist_items]]

    # Every product id a tool has returned in this thread. add_to_shortlist
    # refuses ids not in here (write-up Q4 covers what this does and doesn't stop).
    seen_product_ids: NotRequired[Annotated[List[str], union_ids]]
