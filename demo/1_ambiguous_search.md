# Demo: 1 ambiguous search

**User:** I need a PG16 cable gland

> tool call `search_products({"query": "PG16 cable gland"})`
> tool result `search_products`: `{"status": "needs_clarification", "question": "I found 2 products that could match 'PG16 cable gland'. Which one do you mean? Some share the same name, so check the code and summary.", "options": [{"id": "P-0018", "code": "CBL-GLD-PG16-BR", "name": "Cable Gland PG16", "category": "Cables & Wiring", "price": 1.55, "currency": "MYR", "uom": "PCS", "stock": 350, "summary": "Brass cable gland, PG16 th... [937 chars]`

**Agent:** I found 2 products that could match 'PG16 cable gland'. Which one do you mean? Some share the same name, so check the code and summary.

1. Cable Gland PG16 (Code: CBL-GLD-PG16-BR) - MYR 1.55 per PCS: Brass cable gland, PG16 thread, nickel plated, IP68.
2. Cable Gland PG16 (Code: CBL-GLD-PG16) - MYR 1.30 per PCS: Nylon cable gland, PG16 thread, IP68 when correctly torqued.

_state: selected=None, shortlist=[]_

---

**User:** the brass one

> tool call `get_product_details({"product_id": "P-0018"})`
> tool result `get_product_details`: `{"status": "ok", "product": {"id": "P-0018", "code": "CBL-GLD-PG16-BR", "name": "Cable Gland PG16", "category": "Cables & Wiring", "price": 1.55, "currency": "MYR", "uom": "PCS", "stock": 350, "description": "Brass cable gland, PG16 thread, nickel plated, IP68."}}`

**Agent:** Cable Gland PG16 (Code: CBL-GLD-PG16-BR), MYR 1.55 per PCS, Stock: 350 PCS.

_state: selected=P-0018, shortlist=[]_

---
