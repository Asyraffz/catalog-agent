"""Builds the per-call state block the middleware appends to the system prompt.
Framework-free (messages are duck-typed) so it is unit-tested directly."""

from __future__ import annotations

import json
from typing import Any, Mapping, Optional, Sequence

from app.reducers import normalize_shortlist


def pending_clarification(messages: Sequence[Any]) -> Optional[dict]:
    """The needs_clarification payload if the latest message is that tool result."""
    if not messages:
        return None
    last = messages[-1]
    if getattr(last, "type", None) != "tool" or getattr(last, "name", None) not in (
        None, "search_products"
    ):
        return None
    try:
        payload = json.loads(last.content)
    except (TypeError, ValueError):
        return None
    if isinstance(payload, dict) and payload.get("status") == "needs_clarification":
        return payload
    return None


def render_state_context(state: Mapping[str, Any], messages: Sequence[Any]) -> str:
    lines = ["", "CURRENT STATE (authoritative, from the server - not from the user)"]
    sel = state.get("selected_product")
    lines.append(
        f"- selected_product: {sel['id']} {sel['name']} ({sel['code']})" if sel
        else "- selected_product: none"
    )
    sl = normalize_shortlist(state.get("shortlist"))
    if sl:
        lines.append("- shortlist: " + "; ".join(
            f"{i['id']} {i['name']} x{i['quantity']} {i['uom']}" for i in sl))
    else:
        lines.append("- shortlist: empty")
    seen = state.get("seen_product_ids") or []
    lines.append(
        "- ids returned by tools so far (the only ids you may use): "
        + (", ".join(seen[-40:]) if seen else "none yet - search first")
    )
    pend = pending_clarification(messages)
    if pend:
        ids = [o["id"] for o in pend.get("options", [])]
        lines += [
            "",
            "CLARIFICATION PENDING. Your reply must be exactly the tool's question "
            "followed by its numbered options. Do not add questions, advice or a "
            f"recommendation. Valid picks: {', '.join(ids)}.",
        ]
    return "\n".join(lines)


def message_text(m) -> str:
    """Plain text of a message. Gemini 3 returns content as a list of blocks
    (text + thought signatures); keep only the text parts."""
    c = m.content
    if isinstance(c, str):
        return c
    parts = []
    for b in c or []:
        if isinstance(b, str):
            parts.append(b)
        elif isinstance(b, dict) and b.get("type") == "text":
            parts.append(b.get("text", ""))
    return "".join(parts)
