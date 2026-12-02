# Demo: 2 state across turns

**User:** Add 5 of FST-HB-M12X50 to my list

> tool call `search_products({"query": "FST-HB-M12X50"})`
> tool result `search_products`: `{"status": "selected", "product": {"id": "P-0001", "code": "FST-HB-M12X50", "name": "Hex Bolt M12 x 50mm", "category": "Fasteners", "price": 1.85, "currency": "MYR", "uom": "PCS", "stock": 420, "summary": "Grade 8.8 zinc-plated hexagon head bolt, coarse thread, 50mm shank."}, "confidence": 1.27, "margin_over_next": 0.53}`
> tool call `add_to_shortlist({"quantity": 5, "product_id": "P-0001"})`
> tool result `add_to_shortlist`: `{"status": "added", "item": {"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "code": "FST-HB-M12X50"}, "quantity_added": 5, "quantity_now_in_shortlist": 5, "uom": "PCS"}`

**Agent:** Added 5 PCS of Hex Bolt M12 x 50mm (FST-HB-M12X50) to your shortlist. You now have 5 PCS in total for this item.

_state: selected=P-0001, shortlist=[('P-0001', 5)]_

---

**User:** Also 10 M12 hex nuts please

> tool call `search_products({"query": "M12 hex nuts"})`
> tool result `search_products`: `{"status": "selected", "product": {"id": "P-0004", "code": "FST-HN-M12", "name": "Hex Nut M12", "category": "Fasteners", "price": 0.35, "currency": "MYR", "uom": "PCS", "stock": 2400, "summary": "Grade 8 zinc-plated hexagon nut to suit M12 coarse thread."}, "confidence": 0.88, "margin_over_next": 0.36}`
> tool call `add_to_shortlist({"quantity": 10, "product_id": "P-0004"})`
> tool result `add_to_shortlist`: `{"status": "added", "item": {"id": "P-0004", "name": "Hex Nut M12", "code": "FST-HN-M12"}, "quantity_added": 10, "quantity_now_in_shortlist": 10, "uom": "PCS"}`

**Agent:** Added 10 PCS of Hex Nut M12 (FST-HN-M12) to your shortlist. You now have 10 PCS in total for this item.

_state: selected=P-0004, shortlist=[('P-0001', 5), ('P-0004', 10)]_

---

**User:** Actually make it 3 more of those hex bolts

> tool call `add_to_shortlist({"quantity": 3, "product_id": "P-0001"})`
> tool result `add_to_shortlist`: `{"status": "added", "item": {"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "code": "FST-HB-M12X50"}, "quantity_added": 3, "quantity_now_in_shortlist": 8, "uom": "PCS"}`

**Agent:** Added 3 more PCS of Hex Bolt M12 x 50mm (FST-HB-M12X50) to your shortlist. You now have 8 PCS in total for this item.

_state: selected=P-0004, shortlist=[('P-0001', 8), ('P-0004', 10)]_

---

**User:** Add 4 M12 flat washers and 2 more hex nuts

> tool call `search_products({"query": "M12 flat washers"})`
> tool call `search_products({"query": "hex nuts"})`
> tool result `search_products`: `{"status": "selected", "product": {"id": "P-0005", "code": "FST-WS-M12", "name": "Flat Washer M12", "category": "Fasteners", "price": 0.12, "currency": "MYR", "uom": "PCS", "stock": 5000, "summary": "Zinc-plated flat washer, 24mm outer diameter."}, "confidence": 0.94, "margin_over_next": 0.73}`
> tool result `search_products`: `{"status": "selected", "product": {"id": "P-0004", "code": "FST-HN-M12", "name": "Hex Nut M12", "category": "Fasteners", "price": 0.35, "currency": "MYR", "uom": "PCS", "stock": 2400, "summary": "Grade 8 zinc-plated hexagon nut to suit M12 coarse thread."}, "confidence": 0.82, "margin_over_next": 0.54}`
> tool call `add_to_shortlist({"quantity": 4, "product_id": "P-0005"})`
> tool call `add_to_shortlist({"quantity": 2, "product_id": "P-0004"})`
> tool result `add_to_shortlist`: `{"status": "added", "item": {"id": "P-0005", "name": "Flat Washer M12", "code": "FST-WS-M12"}, "quantity_added": 4, "quantity_now_in_shortlist": 4, "uom": "PCS"}`
> tool result `add_to_shortlist`: `{"status": "added", "item": {"id": "P-0004", "name": "Hex Nut M12", "code": "FST-HN-M12"}, "quantity_added": 2, "quantity_now_in_shortlist": 12, "uom": "PCS"}`

**Agent:** Added 4 PCS of Flat Washer M12 (FST-WS-M12) and 2 more PCS of Hex Nut M12 (FST-HN-M12) to your shortlist. You now have 4 PCS of flat washers and 12 PCS of hex nuts in total.

_state: selected=P-0004, shortlist=[('P-0001', 8), ('P-0004', 12), ('P-0005', 4)]_

---

**User:** Show me my shortlist

> tool call `view_shortlist({})`
> tool result `view_shortlist`: `{"status": "ok", "items": [{"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "code": "FST-HB-M12X50", "quantity": 8, "uom": "PCS", "unit_price": 1.85, "line_total": 14.8}, {"id": "P-0004", "name": "Hex Nut M12", "code": "FST-HN-M12", "quantity": 12, "uom": "PCS", "unit_price": 0.35, "line_total": 4.2}, {"id": "P-0005", "name": "Flat Washer M12", "code": "FST-WS-M12", "quantity": 4, "uom": "PCS", "un... [512 chars]`

**Agent:** Your shortlist contains:
- Hex Bolt M12 x 50mm (FST-HB-M12X50): 8 PCS × MYR 1.85 = MYR 14.80
- Hex Nut M12 (FST-HN-M12): 12 PCS × MYR 0.35 = MYR 4.20
- Flat Washer M12 (FST-WS-M12): 4 PCS × MYR 0.12 = MYR 0.48

Subtotal: MYR 19.48 (Total units: 24 PCS)

_state: selected=P-0004, shortlist=[('P-0001', 8), ('P-0004', 12), ('P-0005', 4)]_

---
