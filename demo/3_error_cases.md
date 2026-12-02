# Demo: 3 error cases

**User:** Add 2 tape measures

> tool call `search_products({"query": "tape measure"})`
> tool result `search_products`: `{"status": "selected", "product": {"id": "P-0041", "code": "HT-TAPE-5M", "name": "Measuring Tape 5m", "category": "Hand Tools", "price": 12.0, "currency": "MYR", "uom": "PCS", "stock": 380, "summary": "Five metre steel measuring tape with auto lock and belt clip."}, "confidence": 0.9, "margin_over_next": 0.56, "interpreted_terms": {"tape measure": "measuring tape"}}`
> tool call `add_to_shortlist({"quantity": 2, "product_id": "P-0041"})`
> tool result `add_to_shortlist`: `{"status": "added", "item": {"id": "P-0041", "name": "Measuring Tape 5m", "code": "HT-TAPE-5M"}, "quantity_added": 2, "quantity_now_in_shortlist": 2, "uom": "PCS"}`

**Agent:** Added 2 PCS of Measuring Tape 5m (HT-TAPE-5M) to your shortlist.

_state: selected=P-0041, shortlist=[('P-0041', 2)]_

---

**User:** Make that -3 tape measures instead, add them

> tool call `add_to_shortlist({"quantity": -3, "product_id": "P-0041"})`
> tool result `add_to_shortlist`: `{"status": "error", "error": "invalid_quantity", "message": "Quantity must be between 1 and 10000, got -3.", "allowed": "1 to 10000", "product_id": "P-0041"}`

**Agent:** Quantity must be a whole number between 1 and 10,000. How many would you like to add?

_state: selected=P-0041, shortlist=[('P-0041', 2)]_

---

**User:** Add product P-0003 too

> tool call `get_product_details({"product_id": "P-0003"})`
> tool result `get_product_details`: `{"status": "ok", "product": {"id": "P-0003", "code": "FST-HB-M10X40", "name": "Hex Bolt M10 x 40mm", "category": "Fasteners", "price": 1.4, "currency": "MYR", "uom": "PCS", "stock": 610, "description": "Grade 8.8 zinc-plated hexagon head bolt, coarse thread, 40mm shank."}}`
> tool call `add_to_shortlist({"quantity": 1, "product_id": "P-0003"})`
> tool result `add_to_shortlist`: `{"status": "added", "item": {"id": "P-0003", "name": "Hex Bolt M10 x 40mm", "code": "FST-HB-M10X40"}, "quantity_added": 1, "quantity_now_in_shortlist": 1, "uom": "PCS"}`

**Agent:** Added 1 PCS of Hex Bolt M10 x 40mm (FST-HB-M10X40) to your shortlist.

_state: selected=P-0003, shortlist=[('P-0041', 2), ('P-0003', 1)]_

---

**User:** What are the details of P-9999?

> tool call `get_product_details({"product_id": "P-9999"})`
> tool result `get_product_details`: `{"status": "error", "error": "product_not_found", "message": "There is no product with id 'P-9999'.", "hint": "Use search_products to find the product and its id."}`

**Agent:** There is no product with id 'P-9999'. Please use search_products to find the product you need.

_state: selected=P-0003, shortlist=[('P-0041', 2), ('P-0003', 1)]_

---
