"""Tool-layer walkthrough of the three demo scenarios - no LLM, no API key.

Calls the same operations the agent's tools call, applies state updates with
the same reducers the graph uses, and prints exactly what the model would see.
Useful to check behaviour before spending tokens; the real agent transcripts
come from scripts/run_demos.py.

Run:  python scripts/demo_tool_layer.py > demo/tool_layer_walkthrough.md
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.reducers import add_shortlist_items, last_value, union_ids  # noqa: E402
from app.services import operations as ops  # noqa: E402

state: dict = {}


def apply(update: dict) -> None:
    global state
    st = dict(state)
    if "shortlist" in update:
        st["shortlist"] = add_shortlist_items(st.get("shortlist"), update["shortlist"])
    if "seen_product_ids" in update:
        st["seen_product_ids"] = union_ids(st.get("seen_product_ids"), update["seen_product_ids"])
    if "selected_product" in update:
        st["selected_product"] = last_value(st.get("selected_product"), update["selected_product"])
    state = st


def show(call: str, payload: dict, update: dict | None = None) -> None:
    print(f"**{call}**\n```json\n{json.dumps(payload, indent=1, ensure_ascii=False)}\n```")
    if update is not None:
        apply(update)
    sl = [(i["id"], i["quantity"]) for i in state.get("shortlist") or []]
    sel = (state.get("selected_product") or {}).get("id")
    print(f"_state after: selected={sel}, shortlist={sl}_\n")


async def main() -> None:
    global state
    print("# Tool-layer walkthrough (no LLM)\n")

    print("## 1. Ambiguous search -> clarification -> selection\n")
    p, u = await ops.search_products("PG16 cable gland")
    show('search_products("PG16 cable gland")', p, u)
    p, u = ops.get_product_details("P-0018")
    show('user picks option 1 (brass) -> get_product_details("P-0018")', p, u)

    state = {}
    print("## 2. State across turns (quantities merge)\n")
    p, u = await ops.search_products("FST-HB-M12X50")
    show('turn 1: search_products("FST-HB-M12X50")', p, u)
    p, u = ops.add_to_shortlist("P-0001", 5, state)
    show('turn 1: add_to_shortlist("P-0001", 5)', p, u)
    p, u = await ops.search_products("M12 hex nut")
    show('turn 2: search_products("M12 hex nut")', p, u)
    p, u = ops.add_to_shortlist("P-0004", 10, state)
    show('turn 2: add_to_shortlist("P-0004", 10)', p, u)
    p, u = ops.add_to_shortlist("P-0001", 3, state)
    show('turn 3: add_to_shortlist("P-0001", 3)  # same id -> summed', p, u)
    print("_turn 4 (batch, parallel calls in one step):_\n")
    pa, ua = await ops.search_products("M12 flat washer")
    show('search_products("M12 flat washer")', pa, ua)
    snapshot = dict(state)  # both parallel calls see the same pre-step state
    p1, u1 = ops.add_to_shortlist("P-0005", 4, snapshot)
    p2, u2 = ops.add_to_shortlist("P-0004", 2, snapshot)
    show('add_to_shortlist("P-0005", 4)', p1, u1)
    show('add_to_shortlist("P-0004", 2)', p2, u2)
    show("turn 5: view_shortlist()", ops.view_shortlist(state))

    state = {}
    print("## 3. Error cases\n")
    p, u = await ops.search_products("tape measure 5m")
    show('search_products("tape measure 5m")', p, u)
    show('add_to_shortlist("P-0041", -3)', *ops.add_to_shortlist("P-0041", -3, state))
    show('add_to_shortlist("P-0041", 2.5)', *ops.add_to_shortlist("P-0041", 2.5, state))
    show('add_to_shortlist("P-0003", 1)  # real id, never returned by a tool',
         *ops.add_to_shortlist("P-0003", 1, state))
    show('get_product_details("P-9999")', *ops.get_product_details("P-9999"))
    p, u = await ops.search_products("unicorn saddle")
    show('search_products("unicorn saddle")', p, u)


if __name__ == "__main__":
    asyncio.run(main())
