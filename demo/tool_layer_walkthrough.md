# Tool-layer walkthrough (no LLM)

## 1. Ambiguous search -> clarification -> selection

**search_products("PG16 cable gland")**
```json
{
 "status": "needs_clarification",
 "question": "I found 2 products that could match 'PG16 cable gland'. Which one do you mean? Some share the same name, so check the code and summary.",
 "options": [
  {
   "id": "P-0018",
   "code": "CBL-GLD-PG16-BR",
   "name": "Cable Gland PG16",
   "category": "Cables & Wiring",
   "price": 1.55,
   "currency": "MYR",
   "uom": "PCS",
   "stock": 350,
   "summary": "Brass cable gland, PG16 thread, nickel plated, IP68.",
   "option": 1,
   "match": 0.92
  },
  {
   "id": "P-0017",
   "code": "CBL-GLD-PG16",
   "name": "Cable Gland PG16",
   "category": "Cables & Wiring",
   "price": 1.3,
   "currency": "MYR",
   "uom": "PCS",
   "stock": 700,
   "summary": "Nylon cable gland, PG16 thread, IP68 when correctly torqued.",
   "option": 2,
   "match": 0.92
  }
 ],
 "agent_instruction": "Show these options as a numbered list (name, code, price, summary) and ask exactly the question above. Ask nothing else. When the user picks, call get_product_details with that option's id."
}
```
_state after: selected=None, shortlist=[]_

**user picks option 1 (brass) -> get_product_details("P-0018")**
```json
{
 "status": "ok",
 "product": {
  "id": "P-0018",
  "code": "CBL-GLD-PG16-BR",
  "name": "Cable Gland PG16",
  "category": "Cables & Wiring",
  "price": 1.55,
  "currency": "MYR",
  "uom": "PCS",
  "stock": 350,
  "description": "Brass cable gland, PG16 thread, nickel plated, IP68."
 }
}
```
_state after: selected=P-0018, shortlist=[]_

## 2. State across turns (quantities merge)

**turn 1: search_products("FST-HB-M12X50")**
```json
{
 "status": "selected",
 "product": {
  "id": "P-0001",
  "code": "FST-HB-M12X50",
  "name": "Hex Bolt M12 x 50mm",
  "category": "Fasteners",
  "price": 1.85,
  "currency": "MYR",
  "uom": "PCS",
  "stock": 420,
  "summary": "Grade 8.8 zinc-plated hexagon head bolt, coarse thread, 50mm shank."
 },
 "confidence": 1.27,
 "margin_over_next": 0.53
}
```
_state after: selected=P-0001, shortlist=[]_

**turn 1: add_to_shortlist("P-0001", 5)**
```json
{
 "status": "added",
 "item": {
  "id": "P-0001",
  "name": "Hex Bolt M12 x 50mm",
  "code": "FST-HB-M12X50"
 },
 "quantity_added": 5,
 "quantity_now_in_shortlist": 5,
 "uom": "PCS"
}
```
_state after: selected=P-0001, shortlist=[('P-0001', 5)]_

**turn 2: search_products("M12 hex nut")**
```json
{
 "status": "selected",
 "product": {
  "id": "P-0004",
  "code": "FST-HN-M12",
  "name": "Hex Nut M12",
  "category": "Fasteners",
  "price": 0.35,
  "currency": "MYR",
  "uom": "PCS",
  "stock": 2400,
  "summary": "Grade 8 zinc-plated hexagon nut to suit M12 coarse thread."
 },
 "confidence": 0.9,
 "margin_over_next": 0.39
}
```
_state after: selected=P-0004, shortlist=[('P-0001', 5)]_

**turn 2: add_to_shortlist("P-0004", 10)**
```json
{
 "status": "added",
 "item": {
  "id": "P-0004",
  "name": "Hex Nut M12",
  "code": "FST-HN-M12"
 },
 "quantity_added": 10,
 "quantity_now_in_shortlist": 10,
 "uom": "PCS"
}
```
_state after: selected=P-0004, shortlist=[('P-0001', 5), ('P-0004', 10)]_

**turn 3: add_to_shortlist("P-0001", 3)  # same id -> summed**
```json
{
 "status": "added",
 "item": {
  "id": "P-0001",
  "name": "Hex Bolt M12 x 50mm",
  "code": "FST-HB-M12X50"
 },
 "quantity_added": 3,
 "quantity_now_in_shortlist": 8,
 "uom": "PCS"
}
```
_state after: selected=P-0004, shortlist=[('P-0001', 8), ('P-0004', 10)]_

_turn 4 (batch, parallel calls in one step):_

**search_products("M12 flat washer")**
```json
{
 "status": "selected",
 "product": {
  "id": "P-0005",
  "code": "FST-WS-M12",
  "name": "Flat Washer M12",
  "category": "Fasteners",
  "price": 0.12,
  "currency": "MYR",
  "uom": "PCS",
  "stock": 5000,
  "summary": "Zinc-plated flat washer, 24mm outer diameter."
 },
 "confidence": 0.95,
 "margin_over_next": 0.74
}
```
_state after: selected=P-0005, shortlist=[('P-0001', 8), ('P-0004', 10)]_

**add_to_shortlist("P-0005", 4)**
```json
{
 "status": "added",
 "item": {
  "id": "P-0005",
  "name": "Flat Washer M12",
  "code": "FST-WS-M12"
 },
 "quantity_added": 4,
 "quantity_now_in_shortlist": 4,
 "uom": "PCS"
}
```
_state after: selected=P-0005, shortlist=[('P-0001', 8), ('P-0004', 10), ('P-0005', 4)]_

**add_to_shortlist("P-0004", 2)**
```json
{
 "status": "added",
 "item": {
  "id": "P-0004",
  "name": "Hex Nut M12",
  "code": "FST-HN-M12"
 },
 "quantity_added": 2,
 "quantity_now_in_shortlist": 12,
 "uom": "PCS"
}
```
_state after: selected=P-0005, shortlist=[('P-0001', 8), ('P-0004', 12), ('P-0005', 4)]_

**turn 5: view_shortlist()**
```json
{
 "status": "ok",
 "items": [
  {
   "id": "P-0001",
   "name": "Hex Bolt M12 x 50mm",
   "code": "FST-HB-M12X50",
   "quantity": 8,
   "uom": "PCS",
   "unit_price": 1.85,
   "line_total": 14.8
  },
  {
   "id": "P-0004",
   "name": "Hex Nut M12",
   "code": "FST-HN-M12",
   "quantity": 12,
   "uom": "PCS",
   "unit_price": 0.35,
   "line_total": 4.2
  },
  {
   "id": "P-0005",
   "name": "Flat Washer M12",
   "code": "FST-WS-M12",
   "quantity": 4,
   "uom": "PCS",
   "unit_price": 0.12,
   "line_total": 0.48
  }
 ],
 "item_count": 3,
 "total_units": 24,
 "subtotal": 19.48,
 "currency": "MYR"
}
```
_state after: selected=P-0005, shortlist=[('P-0001', 8), ('P-0004', 12), ('P-0005', 4)]_

## 3. Error cases

**search_products("tape measure 5m")**
```json
{
 "status": "selected",
 "product": {
  "id": "P-0041",
  "code": "HT-TAPE-5M",
  "name": "Measuring Tape 5m",
  "category": "Hand Tools",
  "price": 12.0,
  "currency": "MYR",
  "uom": "PCS",
  "stock": 380,
  "summary": "Five metre steel measuring tape with auto lock and belt clip."
 },
 "confidence": 0.96,
 "margin_over_next": 0.63,
 "interpreted_terms": {
  "tape measure": "measuring tape"
 }
}
```
_state after: selected=P-0041, shortlist=[]_

**add_to_shortlist("P-0041", -3)**
```json
{
 "status": "error",
 "error": "invalid_quantity",
 "message": "Quantity must be between 1 and 10000, got -3.",
 "allowed": "1 to 10000",
 "product_id": "P-0041"
}
```
_state after: selected=P-0041, shortlist=[]_

**add_to_shortlist("P-0041", 2.5)**
```json
{
 "status": "error",
 "error": "invalid_quantity",
 "message": "Quantity must be a whole number, got 2.5.",
 "allowed": "1 to 10000",
 "product_id": "P-0041"
}
```
_state after: selected=P-0041, shortlist=[]_

**add_to_shortlist("P-0003", 1)  # real id, never returned by a tool**
```json
{
 "status": "error",
 "error": "unverified_product_id",
 "message": "'P-0003' exists, but no search or lookup in this conversation returned it, so I can't be sure it's the product the user means.",
 "hint": "Call search_products (or get_product_details if the user typed this id themselves) before adding it."
}
```
_state after: selected=P-0041, shortlist=[]_

**get_product_details("P-9999")**
```json
{
 "status": "error",
 "error": "product_not_found",
 "message": "There is no product with id 'P-9999'.",
 "hint": "Use search_products to find the product and its id."
}
```
_state after: selected=P-0041, shortlist=[]_

**search_products("unicorn saddle")**
```json
{
 "status": "no_results",
 "message": "Sorry, nothing in the catalog matches 'unicorn saddle'.",
 "closest_names": [
  "Cordless Drill 18V",
  "Cordless Drill 18V Kit",
  "Angle Grinder 4 inch"
 ],
 "categories": [
  "Adhesives & Sealants",
  "Cables & Wiring",
  "Circuit Protection",
  "Electrical",
  "Fasteners",
  "Hand Tools",
  "Plumbing",
  "Power Tools",
  "Safety Equipment"
 ],
 "tip": "Try the product type (e.g. 'cable gland'), a size (e.g. 'M12'), or a SKU code."
}
```
_state after: selected=P-0041, shortlist=[]_

