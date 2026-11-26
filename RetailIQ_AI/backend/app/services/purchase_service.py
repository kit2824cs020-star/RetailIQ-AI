"""Supplier purchases. status='received' adds stock immediately; status='ordered' is an open
purchase order (counts as 'incoming' in BUY TODAY) that adds stock only when received."""
from __future__ import annotations
from app.services import audit, stock as stock_svc
from app.services.utils import (ServiceError, new_id, now_iso, today, r2, r4, convert_qty, norm_unit, next_seq,
                                clean, parse_date)


def _lines(db, business, items):
    bid = business["_id"]
    if not items:
        raise ServiceError(422, "Add at least one product to the purchase.")
    out = []
    for i, it in enumerate(items, 1):
        p = db["products"].find_one({"_id": it.get("product_id"), "business_id": bid})
        if not p:
            raise ServiceError(404, f"Line {i}: product not found.")
        try:
            entered = float(it.get("quantity"))
            unit_cost_entered = float(it.get("unit_cost"))
        except (TypeError, ValueError):
            raise ServiceError(422, f"Line {i} ({p['name']}): enter valid quantity and purchase price.")
        if entered <= 0:
            raise ServiceError(422, f"Line {i} ({p['name']}): quantity must be greater than 0.")
        if unit_cost_entered < 0:
            raise ServiceError(422, f"Line {i} ({p['name']}): price cannot be negative.")
        eu = norm_unit(it.get("unit")) or p["unit"]
        qty = r4(convert_qty(entered, eu, p["unit"]))
        # unit_cost is entered per ENTERED unit; store per product unit so costing is consistent
        cost_per_unit = r4(unit_cost_entered * entered / qty) if qty else 0
        exp = parse_date(it.get("expiry_date"), "expiry date")
        out.append({"product_id": p["_id"], "name": p["name"], "sku": p.get("sku"), "unit": p["unit"],
                    "quantity": qty, "entered_quantity": entered, "entered_unit": eu, "unit_cost": cost_per_unit,
                    "line_total": r2(entered * unit_cost_entered), "batch_no": (it.get("batch_no") or "").strip() or None,
                    "expiry_date": exp.isoformat() if exp else None})
    return out


def _apply_receipt(db, business, user, purchase):
    """Add stock, maintain moving-average cost, expiry/batch, ledger rows."""
    bid = business["_id"]
    for l in purchase["items"]:
        p = db["products"].find_one({"_id": l["product_id"], "business_id": bid})
        if not p:
            continue
        old_stock = max(p.get("stock") or 0, 0)
        new_cost = l["unit_cost"] if old_stock <= 0 else r4(
            (old_stock * (p.get("cost_price") or 0) + l["quantity"] * l["unit_cost"]) / (old_stock + l["quantity"]))
        upd = {"cost_price": r2(new_cost), "last_purchase_cost": l["unit_cost"]}
        if l.get("expiry_date"):
            # single-expiry model: keep the earliest date unless the shelf was empty
            cur = p.get("expiry_date")
            if old_stock <= 0 or not cur or l["expiry_date"] < cur:
                upd["expiry_date"] = l["expiry_date"]
        if l.get("batch_no") and (old_stock <= 0 or not p.get("batch_no")):
            upd["batch_no"] = l["batch_no"]
        db["products"].update_one({"_id": p["_id"], "business_id": bid}, {"$set": upd})
        after = stock_svc.add(db, bid, p["_id"], l["quantity"])
        stock_svc.record_movement(db, bid, after, l["quantity"], "PURCHASE", "purchase", purchase["_id"],
                                  purchase["po_no"], f"From {purchase.get('supplier_name') or 'supplier'}", user,
                                  after["stock"], when_date=parse_date(purchase["date"]))


def create(db, business, user, p: dict, when_date=None):
    bid = business["_id"]
    lines = _lines(db, business, p.get("items"))
    status = p.get("status", "received")
    if status not in ("received", "ordered"):
        raise ServiceError(422, "Status must be 'received' or 'ordered'.")
    sup_id, sup_name = p.get("supplier_id") or None, None
    if sup_id:
        s = db["suppliers"].find_one({"_id": sup_id, "business_id": bid})
        if not s:
            raise ServiceError(422, "Selected supplier does not exist.")
        sup_name = s["name"]
    elif (p.get("supplier_name") or "").strip():
        sup_name = p["supplier_name"].strip()
    invoice = (p.get("invoice_no") or "").strip()
    if invoice and sup_id and db["purchases"].find_one({"business_id": bid, "supplier_id": sup_id, "invoice_no": invoice,
                                                         "status": {"$ne": "cancelled"}}):
        raise ServiceError(409, f"Invoice {invoice} from this supplier is already recorded (duplicate purchase blocked).",
                           "duplicate_invoice")
    pdate = parse_date(p.get("date")) or when_date or today()
    expected = parse_date(p.get("expected_date"), "expected date")
    subtotal = r2(sum(l["line_total"] for l in lines))
    tax = r2(p.get("tax") or 0)
    other = r2(p.get("other_charges") or 0)
    if tax < 0 or other < 0:
        raise ServiceError(422, "Tax / charges cannot be negative.")
    seq = next_seq(db, bid, "po")
    doc = {"_id": new_id(), "business_id": bid, "po_no": f"PUR-{seq:06d}", "supplier_id": sup_id,
           "supplier_name": sup_name, "invoice_no": invoice or None, "date": pdate.isoformat(),
           "expected_date": expected.isoformat() if expected else None, "status": status, "items": lines,
           "subtotal": subtotal, "tax": tax, "other_charges": other, "total": r2(subtotal + tax + other),
           "notes": (p.get("notes") or "").strip(), "source": p.get("source", "manual"), "scan_id": p.get("scan_id"),
           "created_by": user.get("name") if user else None, "created_at": now_iso(),
           "received_at": now_iso() if status == "received" else None}
    db["purchases"].insert_one(doc)
    if status == "received":
        try:
            _apply_receipt(db, business, user, doc)
        except Exception:
            db["purchases"].delete_one({"_id": doc["_id"]})
            raise
    audit.log(db, bid, user, "create_purchase", "purchase", doc["_id"],
              {"po_no": doc["po_no"], "status": status, "total": doc["total"]})
    if p.get("scan_id"):
        db["scans"].update_one({"_id": p["scan_id"], "business_id": bid}, {"$set": {"status": "confirmed", "confirmed_ref": doc["po_no"]}})
    return clean(doc)


def receive(db, business, user, purchase_id):
    bid = business["_id"]
    claimed = db["purchases"].find_one_and_update(
        {"_id": purchase_id, "business_id": bid, "status": "ordered"},
        {"$set": {"status": "received", "received_at": now_iso(), "date": today().isoformat()}}, return_document=True)
    if not claimed:
        cur = db["purchases"].find_one({"_id": purchase_id, "business_id": bid})
        if not cur:
            raise ServiceError(404, "Purchase order not found.")
        raise ServiceError(409, f"Purchase is already {cur['status']}.")
    _apply_receipt(db, business, user, claimed)
    audit.log(db, bid, user, "receive_purchase", "purchase", purchase_id, {"po_no": claimed["po_no"]})
    return clean(claimed)


def cancel(db, business, user, purchase_id):
    claimed = db["purchases"].find_one_and_update(
        {"_id": purchase_id, "business_id": business["_id"], "status": "ordered"},
        {"$set": {"status": "cancelled"}}, return_document=True)
    if not claimed:
        raise ServiceError(409, "Only open purchase orders can be cancelled.")
    audit.log(db, business["_id"], user, "cancel_purchase", "purchase", purchase_id)
    return clean(claimed)


def get(db, business, pid):
    p = db["purchases"].find_one({"_id": pid, "business_id": business["_id"]})
    if not p:
        raise ServiceError(404, "Purchase not found.")
    return clean(p)


def list_purchases(db, business, status=None, supplier_id=None, date_from=None, date_to=None, page=1, page_size=20):
    q = {"business_id": business["_id"]}
    if status:
        q["status"] = status
    if supplier_id:
        q["supplier_id"] = supplier_id
    if date_from or date_to:
        q["date"] = {}
        if date_from:
            q["date"]["$gte"] = parse_date(date_from).isoformat()
        if date_to:
            q["date"]["$lte"] = parse_date(date_to).isoformat()
    rows = list(db["purchases"].find(q).sort("date", -1))
    total = len(rows)
    page_size = max(1, min(int(page_size), 100))
    pages = max(1, -(-total // page_size))
    page = max(1, min(int(page), pages))
    items = clean(rows[(page - 1) * page_size: page * page_size])
    for r in items:
        r["item_count"] = len(r["items"])
    return {"items": items, "total": total, "page": page, "pages": pages,
            "sum_total": r2(sum(r["total"] for r in rows if r["status"] == "received"))}


def incoming_by_product(db, business_id) -> dict:
    """Quantity on open purchase orders per product (for BUY TODAY)."""
    inc: dict = {}
    for po in db["purchases"].find({"business_id": business_id, "status": "ordered"}):
        for l in po["items"]:
            inc[l["product_id"]] = inc.get(l["product_id"], 0) + l["quantity"]
    return inc
