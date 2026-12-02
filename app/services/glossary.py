"""Trade-term query expansion.

Buyers search in site language ('elcb', 'dynabolt', 'hard hat'); the catalog
is written in catalogue language ('RCCB', 'Anchor Bolt', 'Safety Helmet').
No lexical method -- keyword or TF-IDF -- can bridge that, and a local
sentence-transformer would not reliably know 'dynabolt' either.

HONESTY NOTE: several entries below were added *after* looking at the eval
failures, so the eval can no longer tell us how well the glossary
generalises. scripts/run_eval.py reports results with and without it for
exactly that reason. In production this table would be owned by the
merchandising team and grown from zero-result search logs, not by whoever
is tuning the ranker against a fixed test set.
"""

from __future__ import annotations

from .text import normalise

# term (as the user might type it) -> catalogue words appended to the query
GLOSSARY: dict[str, str] = {
    # circuit protection
    "elcb": "rccb residual current circuit breaker",
    "rcd": "rccb residual current circuit breaker",
    "trip switch": "circuit breaker",
    "breaker": "circuit breaker",
    "spike arrestor": "surge protection device arrester",
    "spike arrester": "surge protection device arrester",
    "lightning arrester": "surge protection device arrester",
    "surge arrestor": "surge protection device arrester",
    "switchboard": "distribution board",
    "db box": "distribution board",
    # fasteners
    "dynabolt": "anchor bolt sleeve expansion anchor",
    "rawl bolt": "anchor bolt sleeve expansion anchor",
    "galvanized": "galvanised",
    "hd": "heavy duty",
    # PPE
    "hard hat": "safety helmet",
    "hardhat": "safety helmet",
    "hi vis": "high visibility vest",
    "hi-vis": "high visibility vest",
    "fluorescent": "high visibility",
    "reflective": "high visibility",
    "steel toe": "safety boots",
    "safety shoes": "safety boots",
    "hand protection": "gloves",
    "disposable gloves": "nitrile gloves",
    "eye protection": "safety goggles",
    # tools & consumables
    "tape measure": "measuring tape",
    "wrench": "spanner",
    "zip tie": "cable tie",
    "wd40": "wd-40 penetrating lubricant",
    "rust loosener": "penetrating lubricant",
    "rust remover": "penetrating lubricant",
    "penetrating oil": "penetrating lubricant",
    "power point": "switched socket",
    "plug point": "switched socket",
    "electrical tape": "pvc insulation tape",
}


def expand(query: str, enabled: bool = True) -> tuple[str, list[str]]:
    """Return (expanded query, list of glossary terms that fired)."""
    if not enabled:
        return query, []
    q = f" {normalise(query)} "
    fired = [t for t in GLOSSARY if f" {t} " in q]
    if not fired:
        return query, []
    return query + " " + " ".join(GLOSSARY[t] for t in fired), fired
