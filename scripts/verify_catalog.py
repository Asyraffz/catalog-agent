"""Black-box checks on CatalogService before building anything on top of it.

Run:  python scripts/verify_catalog.py

Each check prints PASS (behaves as the signature/README says) or FINDING
(it does not, or the data contradicts the schema). Nothing here patches the
service; the adapter in app/services/catalog_client.py works around what is
found.
"""

from __future__ import annotations

import asyncio
import copy
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import CatalogService, ProductNotFound  # noqa: E402

results: list[tuple[str, str, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append(("PASS" if ok else "FINDING", name, detail))


def main() -> int:
    svc = CatalogService()
    rows = svc.all_products()

    # --- search(): category filter -------------------------------------
    for cat in svc.list_categories():
        hits = svc.search("cable", category=cat, limit=100)
        wrong = [h["id"] for h in hits if h["category"] != cat]
        if wrong:
            check(
                "search(category=...) restricts results to that category",
                False,
                f"category={cat!r} returned {len(wrong)} rows from other "
                f"categories, e.g. {wrong[:3]}. The filtered list is built "
                f"and then never used: lookup() runs over every row.",
            )
            break
    else:
        check("search(category=...) restricts results to that category", True)

    # --- search(): paging, strict mode ---------------------------------
    full = svc.search("cable", limit=100)
    paged = []
    for off in range(0, len(full), 3):
        paged += svc.search("cable", limit=3, offset=off)
    check(
        "strict paging: concatenated pages == unpaged result",
        [r["id"] for r in paged] == [r["id"] for r in full],
    )
    neg = svc.search("cable", limit=3, offset=-2)
    check(
        "strict paging: negative offset rejected or treated as 0",
        [r["id"] for r in neg] == [r["id"] for r in full[:3]],
        f"offset=-2 silently returned {[r['id'] for r in neg]} (Python "
        f"negative slice rows[-2:1]) instead of raising or clamping to 0",
    )

    # --- search(): paging, legacy mode ---------------------------------
    legacy = CatalogService(page_mode="legacy")
    past_end = legacy.search("cable", limit=5, offset=1000)
    check(
        "legacy paging: offset past the end returns no rows",
        past_end == [],
        f"offset=1000 returned {len(past_end)} rows (the last page, again). "
        f"A caller paging until it gets an empty page never terminates.",
    )
    mid = legacy.search("cable", limit=5, offset=3)
    check(
        "legacy paging: offset is honoured exactly",
        [r["id"] for r in mid] == [r["id"] for r in full[3:8]],
        f"offset=3 snapped to the page boundary (offset 0): "
        f"{[r['id'] for r in mid]} vs expected {[r['id'] for r in full[3:8]]}",
    )

    # --- get_product(): isolation --------------------------------------
    pid = rows[0]["id"]
    before = copy.deepcopy(svc.get_product(pid))
    svc.get_product(pid)["price"] = -1
    after_price = svc.get_product(pid)["price"]
    leaked_into_search = svc.search(before["name"], limit=1)[0]["price"]
    svc.get_product(pid)["price"] = before["price"]  # restore
    check(
        "get_product() returns a copy (caller mutation cannot corrupt catalog)",
        after_price == before["price"],
        f"mutating the returned dict changed the catalog: price became "
        f"{after_price}, and search() then served {leaked_into_search}. "
        f"all_products() copies the list but not the rows, same problem.",
    )
    try:
        svc.get_product("P-9999")
        check("get_product() raises ProductNotFound on unknown id", False)
    except ProductNotFound:
        check("get_product() raises ProductNotFound on unknown id", True)
    try:
        svc.get_product(" P-0001")
        check("get_product() tolerant of whitespace", True)
    except ProductNotFound:
        check("get_product() tolerant of whitespace", False,
              "' P-0001' raises ProductNotFound; ids must be stripped by caller")

    # --- search_async(): really async? ---------------------------------
    a = asyncio.run(svc.search_async("hex bolt"))
    check("search_async() returns same rows as search()",
          [r["id"] for r in a] == [r["id"] for r in svc.search("hex bolt")])
    check(
        "search_async() does not block the event loop",
        False,
        "it awaits sleep(0) once then runs the sync search on the loop "
        "thread. Fine for 63 in-memory rows, not for a real remote API.",
    )

    # --- search(): exact SKU lookups -----------------------------------
    for r in rows:
        hits = svc.search(r["code"].strip(), limit=1)
        if not hits or hits[0]["id"] != r["id"]:
            check(
                f"searching a product's own code returns it first ({r['id']})",
                False,
                f"code {r['code']!r} -> top hit "
                f"{hits[0]['id'] if hits else None}",
            )
    typed_dash = svc.search("MCB-63A-C", limit=3)
    check(
        "ASCII-typed SKU finds the en-dash SKU 'MCB–63A–C' (P-0024)",
        "P-0024" in [h["id"] for h in typed_dash[:1]],
        f"'MCB-63A-C' -> {[h['id'] for h in typed_dash]}",
    )

    # --- data vs schema ------------------------------------------------
    cats = svc.list_categories()
    near = [c for c in cats if c + "s" in cats]
    check("categories are distinct concepts", not near,
          f"near-duplicates: {[(c, c + 's') for c in near]} "
          f"(README says 10 categories; there are 9 real ones)")
    bad_ids = [r["id"] for r in rows if not r["id"].startswith("P-")]
    check("ids share one format", not bad_ids, f"non 'P-' ids: {bad_ids}")
    ws = [r["id"] for r in rows if r["code"] != r["code"].strip()]
    check("codes have no stray whitespace", not ws, f"{ws}")
    nonascii = [(r["id"], r["code"]) for r in rows if not r["code"].isascii()]
    check("codes are ASCII", not nonascii, f"{nonascii}")
    lower = [(r["id"], r["code"]) for r in rows if r["code"] != r["code"].upper()]
    check("codes are upper-case SKUs", not lower, f"{lower}")
    swapped = [(r["id"], r["code"], r["name"]) for r in rows
               if " " in r["code"].strip() or " " not in r["name"]]
    check("name/code fields are not swapped", not swapped, f"{swapped}")
    dup = [n for n, c in Counter(r["name"] for r in rows).items() if c > 1]
    check("names are unique", not dup,
          f"{dup} -> {[r['id'] for r in rows if r['name'] in dup]} "
          f"(only the description tells them apart)")
    nulls = [(r["id"], k) for r in rows for k in ("price", "stock") if r[k] is None]
    check("price/stock populated", not nulls, f"{nulls}")
    big = [(r["id"], len(json.dumps(r))) for r in rows if len(json.dumps(r)) > 2000]
    check("every row fits the 2,000-char tool budget", not big, f"{big}")

    width = max(len(n) for _, n, _ in results)
    for status, name, detail in results:
        print(f"{status:<8} {name:<{width}}")
        if status == "FINDING" and detail:
            print(f"{'':<9}-> {detail}")
    print(f"\n{sum(s == 'FINDING' for s, _, _ in results)} findings, "
          f"{sum(s == 'PASS' for s, _, _ in results)} passes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
