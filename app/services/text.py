"""Text normalisation shared by both search strategies.

The catalog is hand-entered, so the same thing is written many ways:
'MCB–63A–C' (en dash), 'CBL-PVC-25 ' (trailing space), 'sw-2g-13a',
'6.0mm' vs '6mm', '18W' vs '18 watt'. Normalising both sides the same way is
cheaper and more predictable than hoping a ranker learns it.
"""

from __future__ import annotations

import re
import unicodedata

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_NUM_UNIT = re.compile(r"^(\d+(?:\.\d+)?)([a-z]+)$")

# Units are folded so '18 watt' == '18W' and '63 amp' == '63A'.
UNIT_ALIASES = {
    "watt": "w", "watts": "w",
    "amp": "a", "amps": "a", "ampere": "a",
    "volt": "v", "volts": "v",
    "metre": "m", "meter": "m", "metres": "m", "meters": "m",
    "inch": "in", "inches": "in",
    "millimetre": "mm", "millimeter": "mm",
}
STOPWORDS = {"with", "for", "the", "and", "of", "to", "x", "a", "an", "can", "my", "some", "i", "need",
             "more", "please", "also", "another", "add", "of", "pcs"}


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").translate(_DASHES)
    return re.sub(r"\s+", " ", text.lower()).strip()


def compact(text: str) -> str:
    """Alphanumerics only: 'WD-40/400ML' -> 'wd40400ml', 'MCB–63A–C' -> 'mcb63ac'."""
    return re.sub(r"[^a-z0-9]", "", normalise(text))


def _stem(tok: str) -> str:
    if tok.isdigit() or not tok.isalpha():
        return tok
    # plain plurals, including short words: nuts -> nut, ties -> tie
    if len(tok) >= 4 and tok.endswith("s") and not tok.endswith("ss") and len(tok) <= 5:
        return tok[:-1]
    if len(tok) <= 4:
        return tok
    for suf in ("ing", "ed", "es", "s"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 4:
            return tok[: -len(suf)]
    return tok


def tokens(text: str, *, drop_stopwords: bool = True) -> list[str]:
    out: list[str] = []
    for raw in _TOKEN.findall(normalise(text)):
        m = _NUM_UNIT.match(raw)
        parts = [m.group(1), m.group(2)] if m else [raw]
        for p in parts:
            if re.fullmatch(r"\d+\.0+", p):
                p = p.split(".")[0]  # '6.0' -> '6'
            p = UNIT_ALIASES.get(p, p)
            if drop_stopwords and p in STOPWORDS:
                continue
            out.append(_stem(p))
    return out
