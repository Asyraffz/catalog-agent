"""Top-1 eval of search_products' ranking against eval/queries.json.

Run:  python scripts/run_eval.py            (prints + writes eval/results.md)

Reports, for each configuration, top-1 accuracy, the failing query names,
which queries the search would auto-select, and -- the number that matters
for an agent -- how many of those auto-selects were wrong.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.catalog_client import CatalogClient  # noqa: E402
from app.services.search import HybridSearcher, SearchConfig  # noqa: E402

QUERIES = json.loads((ROOT / "eval" / "queries.json").read_text())

# The one tuning change: split the single exact-match bonus into code vs name.
BEFORE = SearchConfig(exact_code_bonus=0.5, exact_name_bonus=0.5)
AFTER = SearchConfig(exact_code_bonus=0.5, exact_name_bonus=0.35)


def run_hybrid(cfg: SearchConfig, rows) -> dict:
    s = HybridSearcher(rows, cfg)
    res = {"fails": [], "auto": [], "auto_wrong": [], "detail": {}}
    for q in QUERIES:
        o = s.search(q["query"])
        top = o.top.row["id"] if o.top else None
        res["detail"][q["query"]] = (top, o.status)
        if top != q["expected_id"]:
            res["fails"].append(f'{q["query"]} (got {top}, want {q["expected_id"]})')
        if o.status == "selected":
            res["auto"].append(q["query"])
            if top != q["expected_id"]:
                res["auto_wrong"].append(q["query"])
    res["score"] = len(QUERIES) - len(res["fails"])
    return res


def run_service(client: CatalogClient) -> dict:
    fails = []
    for q in QUERIES:
        hits = client.service_keyword_search(q["query"], limit=1)
        top = hits[0]["id"] if hits else None
        if top != q["expected_id"]:
            fails.append(f'{q["query"]} (got {top}, want {q["expected_id"]})')
    return {"score": len(QUERIES) - len(fails), "fails": fails}


def names(fails):
    return {f.split(" (got")[0] for f in fails}


def main() -> None:
    client = CatalogClient()
    rows = client.all_products()
    n = len(QUERIES)
    out: list[str] = ["# Eval results", ""]

    base = run_service(client)
    out += [f"## CatalogService.search (reference keyword ranking): {base['score']}/{n}",
            "Failing:", *[f"- {f}" for f in base["fails"]], ""]

    for glossary in (False, True):
        label = "glossary ON (contaminated: entries written after seeing failures)" \
            if glossary else "glossary OFF (the number I trust)"
        b = run_hybrid(BEFORE.with_(use_glossary=glossary), rows)
        a = run_hybrid(AFTER.with_(use_glossary=glossary), rows)
        fixed = names(b["fails"]) - names(a["fails"])
        broke = names(a["fails"]) - names(b["fails"])
        out += [f"## Hybrid, {label}", ""]
        for tag, r in (("Before (exact_name_bonus = exact_code_bonus = 0.5)", b),
                       ("After  (exact_name_bonus 0.5 -> 0.35)", a)):
            out += [f"### {tag}: {r['score']}/{n}",
                    "Failing:" if r["fails"] else "Failing: none",
                    *[f"- {f}" for f in r["fails"]],
                    f"Auto-selected {len(r['auto'])}/{n}; wrong auto-selects: "
                    f"{len(r['auto_wrong'])} {r['auto_wrong'] or ''}", ""]
        out += [f"Fixed by the change: {sorted(fixed) or 'none'}",
                f"Broken by the change: {sorted(broke) or 'none'}",
                f"vs CatalogService: hybrid wins on "
                f"{sorted(names(base['fails']) - names(a['fails']))}; "
                f"hybrid loses on {sorted(names(a['fails']) - names(base['fails'])) or 'none'}",
                ""]

    probes = json.loads((ROOT / "eval" / "probes.json").read_text())
    out += ["## Probe set: queries for products we do NOT stock (should never auto-select)",
            "Written by me after reading the data - a sanity check, not a benchmark.", ""]
    for veto in (False, True):
        s = HybridSearcher(rows, AFTER.with_(numeric_veto=veto))
        bad = [f'{p["query"]} -> {s.search(p["query"]).top.row["id"]} ({p["why"]})'
               for p in probes if s.search(p["query"]).status == "selected"]
        out += [f"### numeric_veto={veto}: {len(bad)}/{len(probes)} wrongly auto-selected",
                *[f"- {b}" for b in bad], ""]

    text = "\n".join(out)
    print(text)
    (ROOT / "eval" / "results.md").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
