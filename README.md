# Product Catalog Research Agent

A LangChain `create_agent` agent that searches a messy product catalog with
hybrid (TF-IDF + keyword) scoring, asks when it isn't sure, and builds a
shortlist with merged quantities across turns.

**Read [`WRITEUP.md`](WRITEUP.md) first.** Eval output: [`eval/results.md`](eval/results.md).
Demos: [`demo/`](demo/).

## Setup

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.10+
pip install -r requirements.txt
cp .env.example .env        # add your API key (free Gemini key works), pick the model
```

## Run

```bash
python scripts/verify_catalog.py   # what's wrong with CatalogService (no key needed)
python scripts/run_eval.py         # top-1 before/after, failing queries, probes (no key)
pytest                             # 67 tests, incl. end-to-end through create_agent
                                   # with a scripted model (no key)
python scripts/chat.py -v          # talk to the agent; -v shows tool calls; /state
python scripts/run_demos.py        # the three demo conversations -> demo/*.md
```

## Layout

```
app/
  agent.py          create_agent(...): model, tools, system prompt, middleware, state
  state.py          AgentState (selected_product, shortlist, seen_product_ids)
  reducers.py       add_shortlist_items (append / sum by id / replace signal), union, last-value
  tools.py          the LangChain tools (thin wrappers -> Commands / dicts)
  middleware.py     StateContextMiddleware + ModelCallLogMiddleware (wrap_model_call)
  prompts.py        system prompt
  services/
    catalog_client.py  defensive adapter over CatalogService (copies, category fix)
    search.py          HybridSearcher: scoring, thresholds, async search
    text.py            normalisation (dashes, units, case)
    glossary.py        trade-term query expansion
    payload.py         2,000-char budgeting of tool results
    operations.py      framework-free tool logic (what the tests hit)
    context.py         state snapshot rendered by the middleware
catalog/ data/ eval/queries.json   starter kit, unmodified
eval/probes.json                   out-of-catalog queries that must not auto-select
scripts/                           verify, eval, chat, demos
tests/
```

## Tools

| tool | async | returns | state |
|---|---|---|---|
| `search_products(query, category?)` | yes | Command | selected_product (on auto-select), seen_product_ids |
| `get_product_details(product_id)` | | Command | selected_product, seen_product_ids |
| `add_to_shortlist(product_id, quantity)` | | Command | shortlist (+ reads state via InjectedState) |
| `view_shortlist()` | | Dict | reads via InjectedState |
| `set_shortlist_quantity(product_id, quantity)` | | Command | shortlist via the replace signal |
| `clear_shortlist()` | | Command | shortlist via the replace signal |

Bonus implemented: **batch operations** (parallel tool calls merged by the reducer).

The agent must be run with `ainvoke`/`astream` because `search_products` is a
coroutine tool; the scripts already do this.
