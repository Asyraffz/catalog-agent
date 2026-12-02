# Write-up

## 1. How the scoring works

Each product gets one score:

```
score = 0.5 × semantic + 0.5 × keyword
      + 0.50  if the query is exactly the product's code
      + 0.35  if the query is exactly the product's name
      + 0.10  if both strategies found it independently
```

**Semantic** is TF-IDF rather than embeddings. It averages two models: one on words (with units normalised, so "18 watt" matches "18W" and "6mm" matches "6.0mm") and one on 3–5 character fragments, which handles "vents" vs "Vented" and small typos. It indexes the name twice, the code, the category and only the first ~240 characters of the description. One product (the gate valve) has a 3,700-character description that matched almost anything; in the kit's own ranker it was the top hit for "rust loosener can".

**Keyword** only looks at name and code: what share of the query's words appear there, weighted so rare words count more than common ones. If the query with punctuation stripped is a substring of the name or code, it scores at least 0.8, which is how "wd40" finds "WD-40/400ML". It checks both fields because some rows have them swapped.

**Why equal weights:** I swept 0.3/0.7, 0.5/0.5 and 0.7/0.3 and top-1 didn't change at all. The failures aren't ranking problems, they're vocabulary problems, so the weights barely matter on this set. Codes get a bigger exact-match bonus than names because I checked: codes are unique in this catalog, names are not (two rows are both "Cable Gland PG16").

**The vocabulary gap.** "elcb", "dynabolt", "hard hat" and "spike arrestor" share nothing with "RCCB", "Anchor Bolt", "Safety Helmet" and "Surge Protection Device". No lexical method can bridge that. I added a small trade-term glossary that expands the query. I wrote some of those entries after seeing which eval queries failed, so the eval can't fairly measure the glossary. That's why I report every number with and without it.

**Auto-select vs ask.** Auto-select needs a score of at least 0.6 and a lead of at least 0.15 over the second result. Below that, if anything scores above 0.12, the tool asks, showing up to 5 options that score at least half as much as the top one (so the list isn't padded with irrelevant products). Otherwise it's "no results" with suggestions. The lead matters more than the score: TF-IDF scores aren't probabilities, but a clear gap between first and second is a reliable signal. There's one extra guard: if the query contains a number the product doesn't have anywhere (a size, rating or length), it can't auto-select.

**Trade-off I accepted:** only 8 of the 20 eval queries auto-select; the rest ask. A wrong auto-select quietly puts the wrong item on someone's purchase list, while a question costs one extra turn. I'd rather ask.

**When auto-select goes wrong.** The eval can't show this, because every eval query refers to a product that exists. So I wrote 12 queries for things the catalog doesn't stock. Without the number guard, 4 of them auto-selected the wrong product: "safety boots size 9" picked Size 7, "pvc pipe 50mm" picked 25mm, and "gate valve 25mm" picked 50mm. When a family has only one member, its lead is huge and the size mismatch is a small part of the score. The guard fixes those three. It can't fix the fourth: "mcb 63a" auto-selects P-0023, but P-0023 and P-0024 have the same SKU once you normalise the dash, so they're almost certainly the same product entered twice. Scoring can't detect a duplicate. Auto-select can also still go wrong when a glossary entry doesn't match what this user means, or when a query has no number and only one family member exists.

## 2. What I verified about CatalogService

I treated it as a black box and wrote `scripts/verify_catalog.py`, which checks each method against what its signature promises and profiles every row. Anything it found is handled in my adapter (`app/services/catalog_client.py`), not patched in the service.

- **The `category` filter does nothing.** It builds the filtered list and then searches all rows anyway. Found by asserting every result's category matches the one requested. I filter myself.
- **`get_product()` returns the catalog's own internal object.** If a caller changes it, the catalog changes for everyone, including later search results. Found by changing a returned price and reading it again. `all_products()` has the same issue. I deep-copy everything at the boundary.
- **Paging is broken in both modes.** In legacy mode an offset past the end returns the last page again (so "keep paging until empty" never ends), and offsets snap to page boundaries. In strict mode a negative offset silently returns nothing. Found by comparing paged results with the unpaged list. I don't page through the service.
- **`search_async` isn't really async.** It yields once, then runs the normal search on the event loop. My async tool runs the two strategies in worker threads instead.
- **Searching a product's own code doesn't always find it first.** That happens for "sw-2g-13a" (lowercase) and "TORQMAX", where the row whose *name* is TORQMAX wins. Typing "MCB-63A-C" with a normal hyphen doesn't find P-0024, whose code uses an en-dash. Found by searching every product's code.
- **Data problems:**
  - "Electrical" and "Electricals" are one category (so 9 categories, not 10).
  - Two ids don't follow the `P-` format.
  - One code has a trailing space.
  - Two rows have name and code swapped.
  - There are duplicate names, and P-0023/P-0024 share a SKU.
  - P-0042 is a stub "brand listing" copying P-0043's price and stock.
  - Two rows have no price and one has no stock. I show these as "price on request" or "stock unknown", never 0, and leave unpriced lines out of the subtotal by name.
- **Not CatalogService, but the same lesson:** `langgraph==1.0.3` accepts any 1.0.x `langgraph-prebuilt`, and pip installed one released a year later that imports names 1.0.3 doesn't have. I found it when the agent failed to import on a clean install, and pinned the version released just before 1.0.3.

**Fitting results in 2,000 characters.** Only the gate valve row is over the limit on its own. When a result is too long, I cut the end of the description first. It's free text, and the part that tells similar products apart is almost always the first sentence ("Brass cable gland" vs "Nylon cable gland"). The detail result says `description_truncated: true` and gives the full length, so the agent knows there's more. Lists (clarification options, the shortlist) carry a one-sentence summary instead of the description. I never drop id, code, name, price, unit or stock, because those are what a buyer decides on. Every tool checks its own size, and the tests cover all 63 rows.

## 3. Eval numbers

The one tuning change: **exact-name bonus lowered from 0.50 to 0.35.** Before, a single exact-match bonus applied equally to names and codes.

| | Before | After |
|---|---|---|
| CatalogService keyword ranking (reference) | 10/20 | – |
| **Hybrid, no glossary** (the number I trust) | 13/20 | **14/20** |
| Hybrid + glossary (contaminated) | 19/20 | 20/20 |

- **Reference failures:** armoured cable 6mm, TORQMAX, wd40, elcb, hard hat with vents, rust loosener can, disposable hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt.
- **Hybrid, no glossary, before:** the six below plus TORQMAX.
- **Hybrid, no glossary, after:** elcb, rust loosener can, disposable hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt. Every one is a vocabulary gap.
- **With glossary:** before, only TORQMAX fails; after, nothing fails.

The change fixed exactly one query (TORQMAX) and broke none. Without the glossary, my failures are a strict subset of the reference ranker's: I win on armoured cable 6mm, wd40, hard hat with vents and TORQMAX, and lose on nothing. Auto-select picked a wrong product zero times in every configuration. The TORQMAX fix rests on a lead of 0.07, which is below the 0.15 needed to auto-select, so the agent still asks. I think that's right, since P-0042 is a stub of P-0043.

**What the eval missed.** In my first live demo, "10 M12 hex nuts" never reached the shortlist. My plural handling skipped short words, so "nuts" didn't match "Nut". The search wasn't confident and asked a question, and the user's next message moved on. No eval query uses a short plural, so the score didn't change. I fixed it, told the agent to leave quantities out of search queries (otherwise "10" looks like a size to the number guard), and added a regression test.

## 4. What stops add_to_shortlist using an invented id?

Three things, and they still leave a gap.

1. **The id must exist.** Unknown ids return `product_not_found`.
2. **The id must have come from a tool.** State has a `seen_product_ids` list that only tool results write to. `add_to_shortlist` refuses a real id that no tool returned in this conversation. Without this, the model could guess "P-0003" from the pattern and it would work.
3. **The middleware lists the legitimate ids** in the system prompt on every model call.

**The gap:** this proves the id came from a tool, not that it's the product the user chose. The model can call `get_product_details` on a guessed id, which adds it to `seen_product_ids`, and then add it. My demo shows exactly this: for "Add product P-0003 too" the agent looked the id up first and then added it. That's fine there, because the user typed the id, but nothing stops it doing the same with an id it made up. Also, all five clarification options count as "seen", so the model could add option 2 when the user picked option 1. A proper fix would be single-use selection handles bound to the options actually shown, or only allowing the id currently in `selected_product`.

The same applies to two other rules that are enforced only by the prompt. "The tool owns the clarification question": the middleware adds a reminder when a clarification is pending, but no code stops the model adding its own question. "Always check with a tool": in one live run the model answered "P-9999 doesn't exist" without calling anything. It was right by luck. I made the prompt stricter and it now calls the tool, but that's still a prompt, not a guarantee.

## 5. What I'd improve with more time

Build an eval I can trust. These 20 queries are now contaminated by my glossary, and 20 is too few to tell weightings apart: three configurations scored identically. I'd collect real search queries, especially ones that returned nothing (which is also where glossary entries should come from), and keep part of them as a held-out test set. I'd make the **wrong auto-select rate** the main metric next to top-1, then compare a real embedding model against TF-IDF and the glossary on that set and set the 0.6 / 0.15 thresholds from data instead of by judgement.

**Bonus: batch operations.** "Add 5 of A and 3 of B" becomes parallel tool calls in one step. The shortlist reducer merges simultaneous writes; demo 2 shows 10 nuts plus 2 more becoming 12, added in the same turn as the washers. I also had to give `selected_product` a last-write-wins reducer: the brief's state has none, and two searches in the same step would both write it and crash LangGraph with `InvalidUpdateError`.
