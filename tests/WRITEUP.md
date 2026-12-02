# Write-up

## 1. The scoring formula

```
score = 0.5·semantic + 0.5·keyword
      + 0.50 if the query is a product code     (after normalising dashes/case/space)
      + 0.35 if the query is a product name
      + 0.10 if both strategies found it        (semantic top-5 AND keyword >= 0.5)
```

**Semantic** is TF-IDF, not embeddings: the average of a word model (unigrams and bigrams over unit-normalised tokens, so `18 watt` = `18W` and `6.0mm` = `6mm`) and a character 3–5-gram model (catches `vents`/`Vented`, typos). It indexes name ×2, code, category and only the **first ~240 characters of the description**. One row (P-0061) has a 3,700-char description that matched unrelated queries in the reference ranker (`rust loosener can` → gate valve). **Keyword** looks only at name and code: the IDF-weighted share of query tokens found there, raised to 0.8 if the query with all punctuation stripped is a substring (`wd40` ⊂ `wd40400ml`). It checks both fields because some rows have them swapped (P-0055's code is "Multi Purpose Lubricant Spray").

**Why these numbers.** I ran a sweep, and 0.3/0.7 and 0.7/0.3 give the *same* top-1. The weights barely matter on this set, because every failure is a vocabulary gap that no weighting can close. So I left them equal. Codes get a bigger exact bonus than names because verification showed codes are unique and names are not (two rows are both "Cable Gland PG16").

**Vocabulary.** `elcb`, `dynabolt`, `hard hat` and `spike arrestor` share no characters with RCCB, Anchor Bolt, Safety Helmet and Surge Protection Device. Neither strategy can bridge that, and I doubt a small local embedding model knows `dynabolt` either. I added a trade glossary that expands the query. **I wrote several entries after seeing the eval failures, so the eval cannot measure it**, and I report results with and without it.

**Auto-select** requires top ≥ 0.6 **and** a margin of ≥ 0.15 over the runner-up. Anything above a floor of 0.12 becomes a clarification of up to 5 options (only options scoring ≥ 50% of the top, so the list isn't padded). Below the floor is `no_results`. The margin does most of the work: TF-IDF scores are not calibrated probabilities, but a clear gap between #1 and #2 is a stable signal. There is also a veto: if the query contains a number (size, rating, length) that appears nowhere in the top product, it cannot auto-select.

**Trade-off accepted:** only 8/20 eval queries auto-select (12 with glossary); the rest ask. A wrong auto-select silently puts the wrong item on a purchase list, while a clarification costs one turn. I chose to ask more often.

**When auto-select goes wrong.** The eval cannot show this, because every eval query names a product that exists. I wrote 12 probe queries for things we *don't* stock. Without the veto, 4 auto-selected the wrong thing: `safety boots size 9` → Size 7, `pvc pipe 50mm` → 25mm, `gate valve 25mm` → 50mm. When a family has one member, the margin is huge and the size mismatch is a small part of the score. The veto fixes three of them. The fourth it can't: `mcb 63a` auto-selects P-0023, but P-0023 and P-0024 have the same SKU once you normalise the en-dash, so they are almost certainly one product entered twice. Scoring can't detect a duplicate when the text differs. Other remaining risks: a glossary entry that is wrong for this user (`switchboard` → distribution board), and a query containing no numbers that matches the only family member.

## 2. What I verified about CatalogService, and how

I wrote `scripts/verify_catalog.py`: black-box property checks against the documented signatures, plus profiling of every row. It doesn't patch anything; `app/services/catalog_client.py` works around what it found.

| Finding | How I found it | What I did |
|---|---|---|
| **`search(category=…)` ignores the category.** It builds the filtered list and then searches every row. | Asserted every result's category equals the one requested, for each category. | Filter in my own code; never trust the service filter. |
| **`get_product()` returns the live internal dict.** A caller mutating it changes the catalog for everyone, including later `search()` results. `all_products()` copies the list but not the rows. | Mutated a returned row, re-read it and searched for it. | Deep-copy at the adapter boundary. |
| Legacy paging: an offset past the end returns the last page again (a "page until empty" loop never ends), and offsets snap to page boundaries. Strict mode: a negative offset silently returns `[]`. | Concatenated pages vs the unpaged result; offset 1000. | Don't page through the service. |
| `search_async` is not really async: it awaits `sleep(0)` once, then runs synchronously on the loop. | Read the source; the check confirms it returns the same rows as `search()`. | My async tool runs both strategies in worker threads. |
| Searching a row's own code fails for P-0031 (lowercase `sw-2g-13a`) and P-0043 (`TORQMAX`, which loses to P-0042, whose *name* is TORQMAX). `MCB-63A-C` typed in ASCII doesn't find P-0024's en-dash SKU first. | Round-tripped every code through `search()`. | Normalise dashes/case/whitespace; rank exact code above exact name. |
| Data: `Electrical` vs `Electricals` (9 real categories, not 10); two ids not in `P-` format (`0090012`); trailing space in a code; swapped name/code (P-0042, P-0055); duplicate names; P-0023/P-0024 the same SKU; null price (2) and stock (1); P-0042 is a "brand listing" stub that duplicates P-0043's price and stock. | Profiling script. | Canonical category alias; nulls shown as "price on request"/"stock unknown", never 0; unpriced lines excluded from the subtotal and named. |
| One row (P-0061, 3,808 chars) can't fit the 2,000-char tool budget. | Measured every row as JSON. | See below. |

**What tool results drop to fit 2,000 chars.** First, the tail of the description: it's free text, and the part that tells products apart is the first sentence ("Brass cable gland" vs "Nylon cable gland"). The detail result truncates at a sentence boundary and says `description_truncated: true` plus the full length, so the agent knows there is more. List results (clarification options, shortlist) carry a one-sentence summary instead of the description. I never drop id, code, name, price, uom or stock, because those are what a buyer decides on. Size is measured on the worst-case serialisation (ASCII-escaped JSON, which turns `–` into `–`), and every tool asserts it. There are tests over all 63 rows.

## 3. Eval numbers (`python scripts/run_eval.py`, full output in `eval/results.md`)

Tuning change: **exact-name bonus 0.50 → 0.35** (before, one exact-match bonus applied to name or code equally).

| | Before | After | Failing after |
|---|---|---|---|
| CatalogService keyword (reference) | 10/20 | – | armoured cable 6mm, TORQMAX, wd40, elcb, hard hat with vents, rust loosener can, disposable hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt |
| **Hybrid, no glossary** (number I trust) | 13/20 (+TORQMAX failing) | **14/20** | elcb, rust loosener can, disposable hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt |
| Hybrid + glossary (contaminated) | 19/20 (TORQMAX) | 20/20 | none |

The change fixed exactly one query, `TORQMAX`, and broke none. Without the glossary, the hybrid's failures are a strict subset of the reference ranker's. It wins on `armoured cable 6mm` (6.0mm = 6mm), `wd40` (compact substring), `hard hat with vents` (char n-grams on "vent") and `TORQMAX`, and loses on nothing. Auto-select was wrong 0 times in every configuration. Caveat: the TORQMAX fix is a 0.07 margin on one query I could see, so the agent still *asks* on TORQMAX (margin < 0.15), which I think is correct given P-0042 is a stub of P-0043.

**What the eval missed.** In the first live demo run the user said "10 M12 hex nuts" and the nuts never reached the shortlist. My stemmer skipped short words, so `nuts` never matched `Nut`. The search was not confident, asked a clarification question, and the user's next message moved on. None of the 20 eval queries uses a short plural, so the eval scored the same before and after the fix. I fixed the stemmer, told the agent to leave quantities out of the search query (otherwise the numeric veto treats "10" as a size), and added a regression test.

## 4. What stops `add_to_shortlist` using an invented product_id?

Three layers, and a hole.

1. **Existence:** `get_product` is called; an id that isn't in the catalog returns `product_not_found`.
2. **Provenance:** state has a `seen_product_ids` field (union reducer), written *only* by tool results, never by the model. `add_to_shortlist` refuses a real id that no tool returned in this thread (`unverified_product_id`). Without this, the model could guess `P-0003` from the id pattern and it would succeed.
3. **Middleware** puts the list of legitimate ids into the system prompt on every model call.

**The hole:** provenance proves the id came from a tool, not that it's the product the *user* chose. (a) The model can call `get_product_details` on a guessed id and launder it into `seen_product_ids`. The guard forces an extra lookup, not a search. (b) All five clarification options become "seen", so the model can add option 2 when the user said option 1, or add one without the user picking at all. (c) Ids stay valid for the whole thread. Fixing it properly means search returning opaque, single-use selection handles bound to the options shown, or requiring that the id being added equals `selected_product`, which only a user pick or a confident search can set. I didn't build that; the current check stops fabrication, not mis-selection.

Related: "the tool owns the clarification question" is also enforced only by the prompt (the middleware adds a "CLARIFICATION PENDING" rule when the last message is that result). Nothing in code stops the model adding its own question.

## 5. With more time

Build an honest eval. The 20 queries are now contaminated by my glossary, and 20 is too few to separate weightings: three different configurations score identically. I'd collect a held-out set from real search logs (especially zero-result searches, which are also where glossary entries should come from), track **wrong auto-select rate** as the primary metric alongside top-1, and then replace the hand glossary with a real embedding model compared on that held-out set. With real data I could also calibrate the 0.6/0.15 thresholds instead of choosing them by eye.

*Bonus chosen: batch operations.* "Add 5 of A and 3 of B" becomes parallel tool calls in one step. The shortlist reducer merges concurrent writes, and `selected_product` has a last-write-wins reducer, because without one two parallel searches both write it and LangGraph raises `InvalidUpdateError`.
