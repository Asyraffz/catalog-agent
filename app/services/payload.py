"""Shape tool results so every one fits in 2,000 characters.

What gets dropped, in order, and why:
  1. Description tail. It is free text (45 to 3,700 chars) and the part the
     agent needs to tell products apart is almost always the first sentence
     (e.g. 'Brass cable gland' vs 'Nylon cable gland'). Spec prose after that
     is the least decision-relevant thing in the row.
  2. Descriptions on clarification candidates beyond the first sentence.
  3. Candidate count (from 5 downward) -- last resort, never seen on this data.
Never dropped: id, code, name, price, currency, uom, stock. Those are what a
buyer decides on, and a missing price must stay visible as null, not vanish.
"""

from __future__ import annotations

import json
from typing import Any

MAX_CHARS = 2000


def size(payload: Any) -> int:
    """Measure both ways the framework might stringify it; take the worst."""
    return max(len(json.dumps(payload, ensure_ascii=False, default=str)),
               len(json.dumps(payload, default=str)),
               len(str(payload)))


def _truncate(text: str, limit: int) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    cut = text[:limit]
    dot = cut.rfind(". ")
    cut = cut[: dot + 1] if dot > limit * 0.4 else cut.rstrip() + "…"
    return cut, True


def first_sentence(text: str, limit: int = 110) -> str:
    end = text.find(". ")
    s = text if end == -1 else text[: end + 1]
    return _truncate(s, limit)[0]


def product_card(row: dict[str, Any]) -> dict[str, Any]:
    """Compact row for lists (search candidates, shortlist)."""
    card = {
        "id": row["id"],
        "code": row["code"],
        "name": row["name"],
        "category": row["category"],
        "price": row["price"],
        "currency": row["currency"],
        "uom": row["uom"],
        "stock": row["stock"],
        "summary": first_sentence(row["description"]),
    }
    notes = data_notes(row)
    if notes:
        card["notes"] = notes
    return card


def data_notes(row: dict[str, Any]) -> list[str]:
    notes = []
    if row["price"] is None:
        notes.append("price not available - quote required")
    if row["stock"] is None:
        notes.append("stock level unknown")
    d = row["description"].lower()
    if "discontinued" in d:
        notes.append("discontinued line")
    if "legacy catalogue" in d:
        notes.append("legacy catalogue row")
    return notes


def product_detail(row: dict[str, Any], budget: int = MAX_CHARS) -> dict[str, Any]:
    """Full row, description trimmed only as far as needed to fit."""
    base = {k: row[k] for k in ("id", "code", "name", "category", "price",
                                "currency", "uom", "stock")}
    notes = data_notes(row)
    if notes:
        base["notes"] = notes
    out = {"status": "ok", "product": {**base, "description": row["description"]}}
    if size(out) <= budget:
        return out
    overhead = size({"status": "ok", "product": {**base, "description": "",
                    "description_truncated": True, "description_full_length": 99999}})
    desc, _ = _truncate(row["description"], max(0, budget - overhead - 20))
    out["product"]["description"] = desc
    out["product"]["description_truncated"] = True
    out["product"]["description_full_length"] = len(row["description"])
    assert size(out) <= budget, size(out)
    return out


def fit(payload: dict[str, Any], list_key: str = "options",
        budget: int = MAX_CHARS) -> dict[str, Any]:
    """Shrink a list-bearing payload until it fits."""
    if size(payload) <= budget:
        return payload
    items = payload.get(list_key) or []
    for it in items:
        it.pop("summary", None)
    while size(payload) > budget and len(items) > 1:
        items.pop()
        payload["truncated"] = True
    if size(payload) > budget:
        raise ValueError(f"payload still {size(payload)} chars")
    return payload
