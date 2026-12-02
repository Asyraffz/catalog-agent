"""Defensive adapter over the third-party CatalogService.

Everything the agent knows about the catalog goes through here. The adapter
works around what scripts/verify_catalog.py found, without patching the
service:

* get_product()/all_products() hand out live references to internal rows ->
  we deep-copy at the boundary so nothing downstream can corrupt the catalog.
* search(category=...) ignores the category -> we filter ourselves.
* ids arrive with stray whitespace from users/LLMs -> we strip before lookup.
* "Electrical" and "Electricals" are one concept -> canonicalised for display
  and filtering, while the raw value is kept on the row.
"""

from __future__ import annotations

import copy
from functools import lru_cache
from typing import Any

from catalog import CatalogService, ProductNotFound

# Data-quality aliases found during verification. Raw values stay on the row;
# these only drive filtering and display.
CATEGORY_ALIASES = {"Electricals": "Electrical"}


def canonical_category(raw: str | None) -> str | None:
    if raw is None:
        return None
    raw = raw.strip()
    return CATEGORY_ALIASES.get(raw, raw)


class CatalogClient:
    def __init__(self, service: CatalogService | None = None):
        self._svc = service or CatalogService()

    # rows ----------------------------------------------------------------
    def all_products(self) -> list[dict[str, Any]]:
        return [self._clean(r) for r in self._svc.all_products()]

    def get_product(self, product_id: str) -> dict[str, Any]:
        """Raises ProductNotFound (re-exported) for unknown ids."""
        pid = (product_id or "").strip()
        if not pid:
            raise ProductNotFound(product_id)
        return self._clean(self._svc.get_product(pid))

    def exists(self, product_id: str) -> bool:
        try:
            self.get_product(product_id)
            return True
        except ProductNotFound:
            return False

    # categories ------------------------------------------------------------
    def categories(self) -> list[str]:
        return sorted({canonical_category(c) for c in self._svc.list_categories()})

    def resolve_category(self, user_value: str | None) -> str | None:
        """Map free text ('electricals', 'cables') to a canonical category."""
        if not user_value:
            return None
        v = user_value.strip().lower()
        cats = self.categories()
        aliased = {k.lower(): t for k, t in CATEGORY_ALIASES.items()}.get(v)
        for c in cats:
            if c.lower() == v or c == aliased:
                return c
        starts = [c for c in cats if c.lower().startswith(v)]
        return starts[0] if len(starts) == 1 else None

    def category_summary(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for r in self.all_products():
            out[r["category"]] = out.get(r["category"], 0) + 1
        return dict(sorted(out.items()))

    # keyword passthrough (used only as the eval baseline) --------------------
    def service_keyword_search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        return [self._clean(r) for r in self._svc.search(query, limit=limit)]

    @staticmethod
    def _clean(row: dict[str, Any]) -> dict[str, Any]:
        r = copy.deepcopy(row)
        r["raw_category"] = r["category"]
        r["category"] = canonical_category(r["category"])
        r["code"] = r["code"].strip()
        return r


@lru_cache(maxsize=1)
def get_client() -> CatalogClient:
    return CatalogClient()


__all__ = ["CatalogClient", "ProductNotFound", "get_client", "canonical_category"]
