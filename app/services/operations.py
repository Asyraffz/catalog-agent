"""Framework-free tool logic.

Each operation returns (payload, state_update). app/tools.py wraps these into
LangChain tools / LangGraph Commands; keeping the logic here means every
behaviour, including the error cases, is unit-tested without an LLM.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Dict, Mapping, Optional, Tuple

from app.reducers import normalize_shortlist, replace_shortlist

from .catalog_client import CatalogClient, ProductNotFound, get_client
from .payload import MAX_CHARS, fit, product_card, product_detail, size
from .glossary import GLOSSARY
from .search import HybridSearcher, SearchConfig

Result = Tuple[Dict[str, Any], Dict[str, Any]]

MAX_QUANTITY = 10_000


@lru_cache(maxsize=1)
def get_searcher() -> HybridSearcher:
    return HybridSearcher(get_client().all_products(), SearchConfig())


def _error(code: str, message: str, **extra: Any) -> Dict[str, Any]:
    return {"status": "error", "error": code, "message": message, **extra}


def _validate_quantity(quantity: Any) -> Optional[Dict[str, Any]]:
    """Returns an error payload, or None if the quantity is acceptable."""
    if isinstance(quantity, bool):
        q = None
    elif isinstance(quantity, int):
        q = quantity
    elif isinstance(quantity, float) and math.isfinite(quantity) and quantity.is_integer():
        q = int(quantity)
    elif isinstance(quantity, str) and quantity.strip().lstrip("-").isdigit():
        q = int(quantity.strip())
    else:
        q = None
    if q is None:
        return _error("invalid_quantity",
                      f"Quantity must be a whole number, got {quantity!r}.",
                      allowed=f"1 to {MAX_QUANTITY}")
    if q < 1 or q > MAX_QUANTITY:
        return _error("invalid_quantity",
                      f"Quantity must be between 1 and {MAX_QUANTITY}, got {q}.",
                      allowed=f"1 to {MAX_QUANTITY}")
    return None


# -- search_products ----------------------------------------------------------
async def search_products(
    query: str,
    category: Optional[str] = None,
    *,
    searcher: Optional[HybridSearcher] = None,
    client: Optional[CatalogClient] = None,
) -> Result:
    searcher = searcher or get_searcher()
    client = client or get_client()
    if not (query or "").strip():
        return _error("empty_query", "Tell me what you're looking for - a product "
                      "name, a description, or a SKU code."), {}

    cat = None
    if category:
        cat = client.resolve_category(category)
        if cat is None:
            return _error("invalid_category", f"'{category}' is not a catalog category.",
                          categories=client.categories()), {}

    out = await searcher.asearch(query, category=cat)

    if out.status == "no_results":
        payload = {
            "status": "no_results",
            "message": f"Sorry, nothing in the catalog matches '{query}'"
                       + (f" in {cat}" if cat else "") + ".",
            "closest_names": searcher.suggestions(query),
            "categories": client.categories(),
            "tip": "Try the product type (e.g. 'cable gland'), a size (e.g. 'M12'), "
                   "or a SKU code.",
        }
        return payload, {}

    if out.status == "selected":
        top = out.top
        card = product_card(top.row)
        payload = {
            "status": "selected",
            "product": card,
            "confidence": round(top.score, 2),
            "margin_over_next": round(out.margin or 0, 2),
        }
        if out.glossary_terms:
            payload["interpreted_terms"] = {t: GLOSSARY[t] for t in out.glossary_terms}
        return fit(payload), {"selected_product": card,
                              "seen_product_ids": [card["id"]]}

    # needs_clarification: the tool owns the question
    opts = []
    for n, s in enumerate(out.options(searcher.config), 1):
        c = product_card(s.row)
        c["option"] = n
        c["match"] = round(s.score, 2)
        opts.append(c)
    same_name = len({o["name"] for o in opts}) < len(opts)
    question = (
        f"I found {len(opts)} products that could match '{query}'. Which one do you mean?"
        if len(opts) > 1 else
        f"I'm not certain - did you mean {opts[0]['name']} ({opts[0]['code']})?"
    )
    if out.unmatched_specs:
        question = (f"I couldn't find an exact match for '{query}' "
                    f"(nothing with {', '.join(out.unmatched_specs)}). "
                    + ("Is one of these what you need?" if len(opts) > 1 else
                       f"The closest is {opts[0]['name']} ({opts[0]['code']}) - is that what you need?"))
    if same_name:
        question += " Some share the same name, so check the code and summary."
    payload = {
        "status": "needs_clarification",
        "question": question,
        "options": opts,
        "agent_instruction": "Show these options as a numbered list (name, code, price, "
                             "summary) and ask exactly the question above. Ask nothing "
                             "else. When the user picks, call get_product_details with "
                             "that option's id.",
    }
    payload = fit(payload, "options")
    return payload, {"seen_product_ids": [o["id"] for o in payload["options"]]}


# -- get_product_details ------------------------------------------------------
def get_product_details(product_id: str, *, client: Optional[CatalogClient] = None) -> Result:
    client = client or get_client()
    try:
        row = client.get_product(product_id)
    except ProductNotFound:
        return _error("product_not_found",
                      f"There is no product with id '{product_id}'.",
                      hint="Use search_products to find the product and its id."), {}
    payload = product_detail(row, MAX_CHARS)
    return payload, {"selected_product": product_card(row),
                     "seen_product_ids": [row["id"]]}


# -- add_to_shortlist ---------------------------------------------------------
def add_to_shortlist(
    product_id: str,
    quantity: Any,
    state: Mapping[str, Any],
    *,
    client: Optional[CatalogClient] = None,
    require_provenance: bool = True,
) -> Result:
    client = client or get_client()
    pid = (product_id or "").strip()

    err = _validate_quantity(quantity)
    if err:
        err["product_id"] = pid
        return err, {}
    qty = int(quantity)

    try:
        row = client.get_product(pid)
    except ProductNotFound:
        return _error("product_not_found", f"There is no product with id '{pid}'.",
                      hint="Search for the product first; only use ids that a "
                           "tool result returned."), {}

    if require_provenance and pid not in (state.get("seen_product_ids") or []):
        return _error(
            "unverified_product_id",
            f"'{pid}' exists, but no search or lookup in this conversation returned it, "
            "so I can't be sure it's the product the user means.",
            hint="Call search_products (or get_product_details if the user typed "
                 "this id themselves) before adding it.",
        ), {}

    existing = next((i["quantity"] for i in normalize_shortlist(state.get("shortlist"))
                     if i["id"] == pid), 0)
    item = {
        "id": row["id"], "code": row["code"], "name": row["name"],
        "quantity": qty, "uom": row["uom"],
        "unit_price": row["price"], "currency": row["currency"],
    }
    warnings = []
    if row["price"] is None:
        warnings.append("No price on file - this line will need a quote.")
    if row["stock"] is None:
        warnings.append("Stock level is unknown for this product.")
    elif existing + qty > row["stock"]:
        warnings.append(f"Requested {existing + qty} {row['uom']} but only "
                        f"{row['stock']} in stock.")
    if "discontinued" in row["description"].lower():
        warnings.append("This is a discontinued line.")
    payload = {
        "status": "added",
        "item": {"id": pid, "name": row["name"], "code": row["code"]},
        "quantity_added": qty,
        "quantity_now_in_shortlist": existing + qty,
        "uom": row["uom"],
    }
    if warnings:
        payload["warnings"] = warnings
    return payload, {"shortlist": [item]}


# -- view_shortlist -----------------------------------------------------------
def view_shortlist(state: Mapping[str, Any]) -> Dict[str, Any]:
    items = normalize_shortlist(state.get("shortlist"))
    if not items:
        return {"status": "empty", "message": "The shortlist is empty."}
    lines, subtotal, unpriced = [], 0.0, []
    for i in items:
        line = {"id": i["id"], "name": i["name"], "code": i["code"],
                "quantity": i["quantity"], "uom": i["uom"],
                "unit_price": i["unit_price"]}
        if i["unit_price"] is None:
            line["line_total"] = None
            unpriced.append(i["name"])
        else:
            line["line_total"] = round(i["unit_price"] * i["quantity"], 2)
            subtotal += line["line_total"]
        lines.append(line)
    payload: Dict[str, Any] = {
        "status": "ok",
        "items": lines,
        "item_count": len(lines),
        "total_units": sum(i["quantity"] for i in items),
        "subtotal": round(subtotal, 2),
        "currency": items[0]["currency"],
    }
    if unpriced:
        payload["subtotal_excludes"] = unpriced
    while size(payload) > MAX_CHARS and len(payload["items"]) > 1:
        payload["items"].pop()
        payload["items_shown"] = len(payload["items"])
    return payload


# -- set_shortlist_quantity / clear (use the reducer's replace signal) ---------
def set_shortlist_quantity(product_id: str, quantity: Any, state: Mapping[str, Any]) -> Result:
    pid = (product_id or "").strip()
    items = normalize_shortlist(state.get("shortlist"))
    if not any(i["id"] == pid for i in items):
        return _error("not_in_shortlist", f"'{pid}' is not on the shortlist.",
                      shortlist_ids=[i["id"] for i in items]), {}
    if quantity in (0, "0"):
        new = [i for i in items if i["id"] != pid]
        return ({"status": "removed", "id": pid},
                {"shortlist": replace_shortlist(new)})
    err = _validate_quantity(quantity)
    if err:
        return err, {}
    for i in items:
        if i["id"] == pid:
            i["quantity"] = int(quantity)
    return ({"status": "updated", "id": pid, "quantity": int(quantity)},
            {"shortlist": replace_shortlist(items)})


def clear_shortlist() -> Result:
    return {"status": "cleared"}, {"shortlist": replace_shortlist([])}
