import asyncio
import json
from pathlib import Path

import pytest

from app.services.catalog_client import CatalogClient
from app.services.search import HybridSearcher, SearchConfig

ROOT = Path(__file__).resolve().parent.parent
QUERIES = json.loads((ROOT / "eval" / "queries.json").read_text())


@pytest.fixture(scope="module")
def rows():
    return CatalogClient().all_products()


@pytest.fixture(scope="module")
def s(rows):
    return HybridSearcher(rows, SearchConfig())


def top1(searcher):
    return sum(
        1 for q in QUERIES
        if (o := searcher.search(q["query"])).top and o.top.row["id"] == q["expected_id"]
    )


def test_eval_floor_without_glossary(rows):
    # regression guard on the uncontaminated number
    assert top1(HybridSearcher(rows, SearchConfig(use_glossary=False))) >= 14


def test_no_wrong_auto_select_on_eval(s):
    for q in QUERIES:
        o = s.search(q["query"])
        if o.status == "selected":
            assert o.top.row["id"] == q["expected_id"], q["query"]


@pytest.mark.parametrize("q", ["cable gland", "helmet", "cordless drill", "MCB-63A-C"])
def test_ambiguous_queries_ask(s, q):
    o = s.search(q)
    assert o.status == "needs_clarification"
    assert len(o.ranked) >= 2


def test_sku_with_typed_dash_finds_en_dash_row(s):
    ids = [x.row["id"] for x in s.search("MCB-63A-C").ranked[:2]]
    assert set(ids) == {"P-0023", "P-0024"}  # same SKU after normalisation


@pytest.mark.parametrize("q", ["xyz unicorn", "laptop", "qqqq"])
def test_nonsense_returns_no_results(s, q):
    assert s.search(q).status == "no_results"


def test_exact_code_auto_selects(s):
    o = s.search("FST-HB-M12X50")
    assert o.status == "selected" and o.top.row["id"] == "P-0001"


def test_category_filter_is_enforced(s):
    o = s.search("cable", category="Plumbing")
    assert all(x.row["category"] == "Plumbing" for x in o.ranked)


def test_async_matches_sync(s):
    a = asyncio.run(s.asearch("brass cable gland pg16"))
    b = s.search("brass cable gland pg16")
    assert [x.row["id"] for x in a.ranked] == [x.row["id"] for x in b.ranked]


PROBES = json.loads((ROOT / "eval" / "probes.json").read_text())


def test_out_of_catalog_sizes_do_not_auto_select(s):
    wrong = [p["query"] for p in PROBES if s.search(p["query"]).status == "selected"]
    # 'mcb 63a' is the known data-duplicate case (P-0023/P-0024), see WRITEUP
    assert wrong == ["mcb 63a"]


@pytest.mark.parametrize("q,want", [("M12 hex nuts", "P-0004"), ("hex nuts", "P-0004"),
                                    ("cable ties", "P-0019"), ("M12 flat washers", "P-0005")])
def test_plurals_auto_select(s, q, want):
    # regression: 'nuts' did not match 'Nut' (found in a live demo run)
    o = s.search(q)
    assert o.status == "selected" and o.top.row["id"] == want
