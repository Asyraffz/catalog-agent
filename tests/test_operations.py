import asyncio

import pytest

from app.reducers import add_shortlist_items, union_ids
from app.services import operations as ops
from app.services.catalog_client import CatalogClient
from app.services.payload import MAX_CHARS, product_detail, size


def search(q, cat=None):
    return asyncio.run(ops.search_products(q, cat))


def apply(state, update):
    """Apply a tool's state update the way the graph's reducers would."""
    st = dict(state)
    if "shortlist" in update:
        st["shortlist"] = add_shortlist_items(st.get("shortlist"), update["shortlist"])
    if "seen_product_ids" in update:
        st["seen_product_ids"] = union_ids(st.get("seen_product_ids"), update["seen_product_ids"])
    if "selected_product" in update:
        st["selected_product"] = update["selected_product"]
    return st


# --- search ------------------------------------------------------------------
def test_selected_updates_state():
    p, u = search("FST-HB-M12X50")
    assert p["status"] == "selected"
    assert u["selected_product"]["id"] == "P-0001"
    assert u["seen_product_ids"] == ["P-0001"]


def test_clarification_returns_question_and_at_most_5_options():
    p, u = search("cable")
    assert p["status"] == "needs_clarification"
    assert p["question"].endswith("?") or "?" in p["question"]
    assert 2 <= len(p["options"]) <= 5
    assert u["seen_product_ids"] == [o["id"] for o in p["options"]]
    assert "selected_product" not in u


def test_same_name_options_are_flagged():
    p, _ = search("cable gland pg16")
    assert "share the same name" in p["question"]


def test_no_results_is_friendly():
    p, u = search("unicorn saddle")
    assert p["status"] == "no_results" and p["closest_names"] and p["categories"]
    assert u == {}


def test_empty_query_and_bad_category():
    assert search("   ")[0]["error"] == "empty_query"
    assert search("cable", "Toys")[0]["error"] == "invalid_category"
    assert search("bell", "electricals")[0]["status"] != "error"  # alias resolves


# --- details ------------------------------------------------------------------
def test_details_not_found():
    p, u = ops.get_product_details("P-9999")
    assert p["error"] == "product_not_found" and u == {}


def test_details_strips_whitespace():
    p, _ = ops.get_product_details("  P-0018 ")
    assert p["product"]["id"] == "P-0018"


# --- add_to_shortlist ---------------------------------------------------------
@pytest.mark.parametrize("q", [0, -3, 2.5, "two", None, True, 10_001, float("nan")])
def test_invalid_quantity(q):
    st = {"seen_product_ids": ["P-0001"]}
    p, u = ops.add_to_shortlist("P-0001", q, st)
    assert p["error"] == "invalid_quantity" and u == {}


def test_quantity_coercions_accepted():
    st = {"seen_product_ids": ["P-0001"]}
    for q in (3, 3.0, "3"):
        assert ops.add_to_shortlist("P-0001", q, st)[0]["status"] == "added"


def test_add_unknown_product():
    p, u = ops.add_to_shortlist("P-4242", 1, {"seen_product_ids": ["P-4242"]})
    assert p["error"] == "product_not_found" and u == {}


def test_add_real_but_unseen_id_is_refused():
    p, u = ops.add_to_shortlist("P-0003", 1, {"seen_product_ids": ["P-0001"]})
    assert p["error"] == "unverified_product_id" and u == {}


def test_multi_turn_quantities_merge_and_view():
    st = {}
    for q in ("hex bolt m12 50", "FST-HB-M12X50"):
        p, u = search(q)
        st = apply(st, u)
    for qty in (5, 3):
        p, u = ops.add_to_shortlist("P-0001", qty, st)
        st = apply(st, u)
    assert p["quantity_now_in_shortlist"] == 8
    v = ops.view_shortlist(st)
    assert v["items"] == [{"id": "P-0001", "name": "Hex Bolt M12 x 50mm",
                           "code": "FST-HB-M12X50", "quantity": 8, "uom": "PCS",
                           "unit_price": 1.85, "line_total": 14.8}]


def test_unpriced_item_excluded_from_subtotal_not_zeroed():
    st = apply({}, search("steel toe boots size 7")[1])
    st = apply(st, ops.add_to_shortlist("P-0053", 2, st)[1])
    v = ops.view_shortlist(st)
    assert v["items"][0]["line_total"] is None
    assert v["subtotal_excludes"] == ["Safety Boots Size 7"]


def test_stock_warning():
    st = {"seen_product_ids": ["P-0061"]}
    p, _ = ops.add_to_shortlist("P-0061", 9999, st)
    assert any("in stock" in w for w in p["warnings"])


def test_set_quantity_and_clear_use_replace_signal():
    st = {"seen_product_ids": ["P-0001", "P-0004"]}
    st = apply(st, ops.add_to_shortlist("P-0001", 5, st)[1])
    st = apply(st, ops.add_to_shortlist("P-0004", 5, st)[1])
    st = apply(st, ops.set_shortlist_quantity("P-0001", 2, st)[1])
    assert [(i["id"], i["quantity"]) for i in st["shortlist"]] == [("P-0001", 2), ("P-0004", 5)]
    st = apply(st, ops.set_shortlist_quantity("P-0004", 0, st)[1])
    assert [i["id"] for i in st["shortlist"]] == ["P-0001"]
    st = apply(st, ops.clear_shortlist()[1])
    assert st["shortlist"] == []
    assert ops.set_shortlist_quantity("P-0001", 1, st)[0]["error"] == "not_in_shortlist"


# --- the 2,000-character budget ----------------------------------------------
def test_every_product_detail_fits():
    for row in CatalogClient().all_products():
        p = product_detail(row)
        assert size(p) <= MAX_CHARS, row["id"]


def test_long_row_is_truncated_and_says_so():
    p, _ = ops.get_product_details("P-0061")
    assert p["product"]["description_truncated"] is True
    assert p["product"]["description_full_length"] > 3000
    assert p["product"]["price"] is not None  # decision fields survive


@pytest.mark.parametrize("q", ["cable", "bolt", "gate valve", "pvc", "safety", "a",
                               "M", "elcb", "valve 50mm", "PLB-VLV-GAT-50"])
def test_search_results_fit(q):
    assert size(search(q)[0]) <= MAX_CHARS


def test_big_shortlist_view_fits():
    rows = CatalogClient().all_products()
    st = {"shortlist": [{"id": r["id"], "name": r["name"], "code": r["code"],
                         "quantity": 1, "uom": r["uom"], "unit_price": r["price"],
                         "currency": "MYR"} for r in rows]}
    v = ops.view_shortlist(st)
    assert size(v) <= MAX_CHARS and v["item_count"] == len(rows)
