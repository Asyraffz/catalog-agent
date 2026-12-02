"""Hybrid product search: TF-IDF semantic + keyword on name/code.

score = W_SEM * semantic + W_KEY * keyword
        + EXACT_CODE_BONUS  if the query *is* a product code
        + EXACT_NAME_BONUS  if the query *is* a product name
        + AGREEMENT_BONUS   if both strategies independently rank the product

Decision on the top result:
    score >= AUTO_SELECT_MIN and (top - runner_up) >= AUTO_SELECT_MARGIN
        -> "selected"
    any result >= NO_RESULT_FLOOR -> "needs_clarification" (top 5)
    otherwise -> "no_results"

Every number lives in SearchConfig so the eval can change one knob at a time.
"""

from __future__ import annotations

import asyncio
import math
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from .glossary import expand
from .text import compact, normalise, tokens


@dataclass(frozen=True)
class SearchConfig:
    w_sem: float = 0.5
    w_key: float = 0.5
    exact_code_bonus: float = 0.5
    exact_name_bonus: float = 0.35
    agreement_bonus: float = 0.1
    agreement_sem_rank: int = 5      # "semantic found it" = in semantic top-k
    agreement_key_min: float = 0.5   # "keyword found it" = keyword >= this
    substring_key_score: float = 0.8  # compact query is a substring of name/code
    auto_select_min: float = 0.6
    auto_select_margin: float = 0.15
    no_result_floor: float = 0.12
    desc_index_chars: int = 240      # how much description the semantic index sees
    use_glossary: bool = True
    numeric_veto: bool = True        # a number in the query the product lacks blocks auto-select
    clarify_top_k: int = 5
    clarify_rel_min: float = 0.5     # options must score >= 50% of the top one

    def with_(self, **kw: Any) -> "SearchConfig":
        return replace(self, **kw)


@dataclass
class Scored:
    row: dict[str, Any]
    score: float
    semantic: float
    keyword: float
    bonuses: dict[str, float] = field(default_factory=dict)

    def explain(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 3),
            "semantic": round(self.semantic, 3),
            "keyword": round(self.keyword, 3),
            **{k: v for k, v in self.bonuses.items() if v},
        }


@dataclass
class SearchOutcome:
    status: str                      # selected | needs_clarification | no_results
    query: str
    expanded_query: str
    glossary_terms: list[str]
    ranked: list[Scored]             # everything above the floor, best first
    margin: float | None = None
    unmatched_specs: list[str] = field(default_factory=list)  # why auto-select was vetoed

    @property
    def top(self) -> Scored | None:
        return self.ranked[0] if self.ranked else None

    def options(self, cfg: "SearchConfig") -> list[Scored]:
        """Clarification choices: real contenders only, not padding."""
        if not self.ranked:
            return []
        cut = self.ranked[0].score * cfg.clarify_rel_min
        return [s for s in self.ranked if s.score >= cut][: cfg.clarify_top_k]


def _first_sentences(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    return cut[: cut.rfind(".") + 1] or cut


class HybridSearcher:
    def __init__(self, rows: list[dict[str, Any]], config: SearchConfig | None = None):
        self.rows = rows
        self.config = config or SearchConfig()
        self._build()

    # -- index ---------------------------------------------------------------
    def _build(self) -> None:
        cfg = self.config
        docs = []
        for r in self.rows:
            desc = _first_sentences(r["description"], cfg.desc_index_chars)
            # name twice: it is the most reliable field; the description is
            # free text of wildly varying length (45 to 3,700 chars).
            docs.append(f'{r["name"]} {r["name"]} {r["code"]} {r["category"]} {desc}')
        self._word = TfidfVectorizer(
            analyzer=lambda s: self._word_ngrams(s), sublinear_tf=True
        )
        self._char = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True,
            preprocessor=normalise,
        )
        self._Xw = self._word.fit_transform(docs)
        self._Xc = self._char.fit_transform(docs)

        # keyword side: name + code only (the brief's "names and codes");
        # both fields, because some rows have them swapped.
        self._key_tokens = [set(tokens(f'{r["name"]} {r["code"]}')) for r in self.rows]
        self._key_compact = [(compact(r["name"]), compact(r["code"])) for r in self.rows]
        self._all_tokens = [
            self._key_tokens[i] | set(tokens(_first_sentences(r["description"], cfg.desc_index_chars)))
            for i, r in enumerate(self.rows)
        ]
        df = Counter(t for ts in self._key_tokens for t in ts)
        n = len(self.rows)
        self._idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
        self._idf_unknown = math.log(n + 1) + 1

    @staticmethod
    def _word_ngrams(s: str) -> list[str]:
        t = tokens(s)
        return t + [f"{a} {b}" for a, b in zip(t, t[1:])]

    # -- strategies ----------------------------------------------------------
    def semantic_scores(self, query: str) -> np.ndarray:
        qw = self._word.transform([query])
        qc = self._char.transform([query])
        return 0.5 * linear_kernel(qw, self._Xw)[0] + 0.5 * linear_kernel(qc, self._Xc)[0]

    def _coverage(self, q_tokens: list[str], i: int) -> float:
        if not q_tokens:
            return 0.0
        w = [self._idf.get(t, self._idf_unknown) for t in q_tokens]
        hit = sum(wi for t, wi in zip(q_tokens, w) if t in self._key_tokens[i])
        return hit / sum(w)

    def keyword_scores(self, query: str, expansion: str | None) -> np.ndarray:
        cfg = self.config
        q_tok = tokens(query)
        x_tok = tokens(expansion) if expansion else []
        qc = compact(query)
        out = np.zeros(len(self.rows))
        for i in range(len(self.rows)):
            k = self._coverage(q_tok, i)
            if x_tok:  # the glossary phrase is an alternative phrasing, not extra words
                k = max(k, self._coverage(x_tok, i))
            name_c, code_c = self._key_compact[i]
            if len(qc) >= 3 and (qc in name_c or qc in code_c):
                k = max(k, cfg.substring_key_score)
            out[i] = k
        return out

    # -- fusion --------------------------------------------------------------
    def search(self, query: str, *, category: str | None = None) -> SearchOutcome:
        expanded, fired, expansion_only = self._expand(query)
        sem = self.semantic_scores(expanded)
        key = self.keyword_scores(query, expansion_only)
        return self._fuse(query, expanded, fired, sem, key, category)

    async def asearch(self, query: str, *, category: str | None = None) -> SearchOutcome:
        """Async form: the two strategies run concurrently in worker threads,
        so a search never blocks the agent's event loop. (If semantic moved to
        a remote embeddings API this is where the real latency win would be.)"""
        expanded, fired, expansion_only = self._expand(query)
        sem, key = await asyncio.gather(
            asyncio.to_thread(self.semantic_scores, expanded),
            asyncio.to_thread(self.keyword_scores, query, expansion_only),
        )
        return self._fuse(query, expanded, fired, sem, key, category)

    def _expand(self, query: str) -> tuple[str, list[str], str | None]:
        expanded, fired = expand(query, self.config.use_glossary)
        return expanded, fired, (expanded[len(query):].strip() or None)

    def _fuse(self, query, expanded, fired, sem, key, category) -> SearchOutcome:
        cfg = self.config
        sem_rank = np.argsort(-sem)
        sem_top = set(sem_rank[: cfg.agreement_sem_rank].tolist())
        qc = compact(query)

        scored: list[Scored] = []
        for i, r in enumerate(self.rows):
            if category and r["category"] != category:
                continue
            name_c, code_c = self._key_compact[i]
            bonuses = {
                "exact_code": cfg.exact_code_bonus if qc and qc == code_c else 0.0,
                "exact_name": cfg.exact_name_bonus if qc and qc == name_c else 0.0,
                "agreement": cfg.agreement_bonus
                if (i in sem_top and key[i] >= cfg.agreement_key_min and sem[i] > 0)
                else 0.0,
            }
            s = cfg.w_sem * sem[i] + cfg.w_key * key[i] + sum(bonuses.values())
            scored.append(Scored(r, float(s), float(sem[i]), float(key[i]), bonuses))

        # deterministic: score desc, then id
        scored.sort(key=lambda x: (-x.score, x.row["id"]))
        ranked = [s for s in scored if s.score >= cfg.no_result_floor]

        if not ranked:
            return SearchOutcome("no_results", query, expanded, fired, [])
        margin = ranked[0].score - (ranked[1].score if len(ranked) > 1 else 0.0)
        unmatched: list[str] = []
        if ranked[0].score >= cfg.auto_select_min and margin >= cfg.auto_select_margin:
            status = "selected"
            if cfg.numeric_veto:
                unmatched = self.unmatched_numbers(query, ranked[0].row)
                if unmatched:
                    status = "needs_clarification"
        else:
            status = "needs_clarification"
        return SearchOutcome(status, query, expanded, fired, ranked, margin, unmatched)

    def unmatched_numbers(self, query: str, row: dict[str, Any]) -> list[str]:
        """Numbers in the query (sizes, ratings, lengths) the product does not
        have anywhere in name, code or description. 'safety boots size 9' must
        not auto-select 'Safety Boots Size 7' just because it is the only boot."""
        i = self.rows.index(row)
        nums = [t for t in tokens(query) if t.replace(".", "", 1).isdigit()]
        return [n for n in nums if n not in self._all_tokens[i]]

    def suggestions(self, query: str, n: int = 3) -> list[str]:
        """For no-result replies: nearest names by character similarity only."""
        sims = 0.5 * linear_kernel(self._char.transform([query]), self._Xc)[0]
        return [self.rows[i]["name"] for i in np.argsort(-sims)[:n]]
