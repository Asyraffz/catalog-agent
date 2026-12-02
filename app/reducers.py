"""Custom state reducers. Pure functions, no framework imports, so they are
unit-tested without LangGraph installed.

LangGraph calls reducer(current, update) for every write to a channel,
including several writes in the same step (parallel tool calls). That is
what makes the batch case work: two add_to_shortlist calls in one turn each
return their own update and the reducer folds both in.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

REPLACE_KEY = "__replace__"


def replace_shortlist(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The replace signal: clears the shortlist and resets it to `items`."""
    return {REPLACE_KEY: True, "items": list(items)}


def _merge_into(base: List[Dict[str, Any]], items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = [copy.deepcopy(i) for i in base]
    index = {i["id"]: n for n, i in enumerate(out)}
    for raw in items:
        item = copy.deepcopy(raw)
        qty = item.get("quantity", 0)
        if item["id"] in index:
            out[index[item["id"]]]["quantity"] += qty
        else:
            index[item["id"]] = len(out)
            out.append(item)
    return out


def normalize_shortlist(value: Any) -> List[Dict[str, Any]]:
    """Coerce whatever is stored in the channel into a clean, id-unique list.

    Needed because LangGraph stores the *first* write to a channel whose type
    it cannot default-construct (Optional[List[...]]) without calling the
    reducer. If that first write were a replace signal or a batch with a
    repeated id, the raw value would sit in state. Readers and the reducer
    both pass through here, so it never matters.
    """
    if value is None:
        return []
    if isinstance(value, dict) and value.get(REPLACE_KEY):
        return _merge_into([], value.get("items") or [])
    if isinstance(value, dict):
        return _merge_into([], [value])
    return _merge_into([], list(value))


def add_shortlist_items(
    current: Optional[List[Dict[str, Any]]],
    update: Optional[Any],
) -> List[Dict[str, Any]]:
    """Append new items; sum quantities for ids already present; honour the
    replace signal. Never mutates its inputs (checkpointed state is shared).

    update may be:
      None                       -> no change
      dict (one item)            -> merged
      list[dict]                 -> each merged in order (duplicates in the
                                    same batch are summed too)
      {"__replace__": True, "items": [...]} -> list reset to items (merged
                                    among themselves, so it is still id-unique)
    """
    current = normalize_shortlist(current)
    if update is None:
        return current
    if isinstance(update, dict) and update.get(REPLACE_KEY):
        return _merge_into([], update.get("items") or [])
    if isinstance(update, dict):
        update = [update]
    return _merge_into(current, list(update))


def union_ids(current: Optional[List[str]], update: Optional[List[str]]) -> List[str]:
    """Order-preserving set union. Records every product id the catalog has
    actually returned to the agent in this thread (provenance)."""
    out = list(current or [])
    seen = set(out)
    for i in update or []:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def last_value(current: Any, update: Any) -> Any:
    """selected_product needs *a* reducer: without one, two searches in the
    same step (the batch case, 'add 5 of A and 3 of B') both write the key and
    LangGraph raises InvalidUpdateError. Last write wins."""
    return update
