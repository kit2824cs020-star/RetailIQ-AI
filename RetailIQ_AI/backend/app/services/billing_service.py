"""POS billing. Bill creation + stock deduction is made safe without needing replica-set
transactions: (1) every deduction is a guarded atomic update ($gte), so stock can never go
negative even with concurrent bills; (2) if anything fails after some lines were deducted,
all deductions are compensated and the bill is never saved."""
from __future__ import annotations
from app.services import audit, stock as stock_svc
from app.services.utils import (ServiceError, new_id, now_iso, now_dt, to_local_date, today, r2, r4, convert_qty,
                                norm_unit, next_seq, clean, parse_date)


def _prepare_lines(db, business, items):
    bid = business["_id"]
    if not items:
        raise ServiceError(422, "Add at least one item to the bill.")
    lines, per_product = [], {}
    for i, it in enumerate(items, 1):
        pid = it.get("product_id")
        p = db["products"].find_one({"_id": pid, "business_id": bid})
        if not p or p.get("active") is False:
            raise ServiceError(404, f"Line {i}: product not found.")
        try:
            entered = float(it.get("quantity"))
        except (TypeError, ValueError):
            raise ServiceError(422, f"Line {i} ({p['name']}): enter a valid quantity.")
        if entered <= 0:
            raise ServiceError(422, f"Line {i} ({p['name']}): quantity must be greater than 0.")
        entered_unit = norm_unit(it.get("unit")) or p["unit"]
        qty = r4(convert_qty(entered, entered_unit, p["unit"]))
        if p["unit"] in ("pcs", "pair", "packet", "bottle", "box", "set", "strip", "dozen") and abs(qty - round(qty)) > 1e-9 and entered_unit == p["unit"]:
            raise ServiceError(422, f"{p['name']} is sold in whole {p['unit']}; got {entered:g}.")
        price = it.get("unit_price")
        price = r2(price if price not in (None, "") else p["selling_price"])
        if price < 0:
            raise ServiceError(422, f"Line {i} ({p['name']}): price cannot be negative.")
        per_product[pid] = per_product.get(pid, 0.0) + qty
        lines.append({"product_id": pid, "name": p["name"], "sku": p.get("sku"), "unit": p["unit"], "quantity": qty,
                      "entered_quantity": entered, "entered_unit": entered_unit, "unit_price": price,
                      "cost_price": p.get("cost_price", 0) or 0, "tax_rate": p.get("tax_rate"),
                      "attributes": p.get("attributes", {}), "_p": p})
    for pid, need in per_product.items():
        p = db["products"].find_one({"_id": pid, "business_id": bid})
        if (p.get("stock") or 0) + 1e-9 < need:
            raise ServiceError(409, f"Insufficient stock for {p['name']}: available {r4(p['stock']):g} {p['unit']}, requested {r4(need):g}.",
                               "insufficient_stock", {"product_id": pid, "available": p["stock"], "requested": need})
    return lines, per_product


def compute_totals(lines, discount, discount_type, default_tax):
    for l in lines:
        l["line_total"] = r2(l["quantity"] * l["unit_price"])
    subtotal = r2(sum(l["line_total"] for l in lines))
    if discount in (None, ""):
        discount = 0
    discount = float(discount)
    if discount < 0:
        raise ServiceError(422, "Discount cannot be negative.")
    disc_amt = r2(subtotal * min(discount, 100) / 100) if discount_type == "percent" else r2(min(discount, subtotal))
    tax = 0.0
    for l in lines:
        share = (l["line_total"] / subtotal) if subtotal else 0
        taxable = l["line_total"] - disc_amt * share
        rate = l["tax_rate"] if l.get("tax_rate") is not None else default_tax
        l["tax_amount"] = r2(taxable * (rate or 0) / 100)
        tax += l["tax_amount"]
    tax = r2(tax)
    total = r2(subtotal - disc_amt + tax)
    return subtotal, disc_amt, tax, total


def create_bill(db, business, user, payload: dict, source="pos", when=None):
    """`when` (aware datetime) lets the demo seeder back-date bills; normal use is 'now'."""
    bid = business["_id"]
    lines, per_product = _prepare_lines(db, business, payload.get("items"))
    default_tax = payload.get("tax_rate")
    if default_tax in (None, ""):
        default_tax = (business.get("settings") or {}).get("tax_rate", 0)
    default_tax = float(default_tax or 0)
    if not 0 <= default_tax <= 100:
        raise ServiceError(422, "Tax rate must be between 0 and 100.")
    subtotal, disc_amt, tax, total = compute_totals(lines, payload.get("discount", 0),
                                                    payload.get("discount_type", "amount"), default_tax)
    pay = (payload.get("payment_method") or "cash").lower()
    if pay not in ("cash", "upi", "card", "credit", "other"):
        raise ServiceError(422, "Invalid payment method.")
    # --- deduct stock (guarded + compensated) ---
    deducted = []
    try:
        for pid, need in per_product.items():
            after = stock_svc.deduct(db, bid, pid, r4(need))
            if after is None:
                p = db["products"].find_one({"_id": pid, "business_id": bid})
                raise ServiceError(409, f"Insufficient stock for {p['name']}: stock changed while billing.",
                                   "insufficient_stock")
            deducted.append((pid, r4(need)))
        stamp = when or now_dt()
        seq = next_seq(db, bid, "bill")
        bill_no = f"INV-{seq:06d}"
        sale_id = new_id()
        for l in lines:
            l.pop("_p", None)
        sale = {"_id": sale_id, "business_id": bid, "bill_no": bill_no, "bill_seq": seq,
                "date": to_local_date(stamp).isoformat(), "created_at": stamp.isoformat(timespec="seconds"),
                "customer_name": (payload.get("customer_name") or "").strip(),
                "customer_phone": (payload.get("customer_phone") or "").strip(),
                "items": lines, "subtotal": subtotal, "discount": disc_amt,
                "discount_input": payload.get("discount", 0), "discount_type": payload.get("discount_type", "amount"),
                "tax_rate": default_tax, "tax": tax, "total": total, "payment_method": pay, "status": "completed",
                "source": source, "scan_id": payload.get("scan_id"), "notes": (payload.get("notes") or "").strip(),
                "created_by": user.get("name") if user else None}
        db["sales"].insert_one(sale)
    except Exception:
        for pid, qty in deducted:
            stock_svc.add(db, bid, pid, qty)
        raise
    for pid, need in per_product.items():
        p = db["products"].find_one({"_id": pid})
        stock_svc.record_movement(db, bid, p, -need, "SALE", "sale", sale_id, bill_no, None, user, p["stock"],
                                  when_date=to_local_date(stamp), created_at=sale["created_at"])
        stock_svc.fix_float(db, bid, pid)
    audit.log(db, bid, user, "create_bill", "sale", sale_id, {"bill_no": bill_no, "total": total, "source": source})
    if payload.get("scan_id"):
        db["scans"].update_one({"_id": payload["scan_id"], "business_id": bid}, {"$set": {"status": "confirmed", "confirmed_ref": bill_no}})
    return clean(sale)


def void_bill(db, business, user, sale_id, reason=""):
    bid = business["_id"]
    s = db["sales"].find_one({"_id": sale_id, "business_id": bid})
    if not s:
        raise ServiceError(404, "Bill not found.")
    if s["status"] == "void":
        raise ServiceError(409, "Bill is already void.")
    # claim the void atomically so a double-click cannot restore stock twice
    claimed = db["sales"].find_one_and_update({"_id": sale_id, "business_id": bid, "status": "completed"},
                                              {"$set": {"status": "void", "void_reason": reason, "voided_at": now_iso()}},
                                              return_document=True)
    if not claimed:
        raise ServiceError(409, "Bill is already void.")
    for l in s["items"]:
        if db["products"].find_one({"_id": l["product_id"], "business_id": bid}):
            after = stock_svc.add(db, bid, l["product_id"], l["quantity"])
            stock_svc.record_movement(db, bid, after, l["quantity"], "VOID", "sale", sale_id, s["bill_no"],
                                      reason or "Bill voided", user, after["stock"])
    audit.log(db, bid, user, "void_bill", "sale", sale_id, {"bill_no": s["bill_no"], "reason": reason})
    return clean(db["sales"].find_one({"_id": sale_id}))


def get_bill(db, business, sale_id):
    s = db["sales"].find_one({"_id": sale_id, "business_id": business["_id"]})
    if not s:
        raise ServiceError(404, "Bill not found.")
    out = clean(s)
    out["store"] = {"name": business["name"], "address": business.get("address"), "phone": business.get("phone"),
                    "gstin": (business.get("settings") or {}).get("gstin"),
                    "footer": (business.get("settings") or {}).get("receipt_footer")}
    return out


def list_bills(db, business, date_from=None, date_to=None, search="", status=None, page=1, page_size=20):
    q = {"business_id": business["_id"]}
    if date_from or date_to:
        q["date"] = {}
        if date_from:
            q["date"]["$gte"] = parse_date(date_from).isoformat()
        if date_to:
            q["date"]["$lte"] = parse_date(date_to).isoformat()
    if status:
        q["status"] = status
    if search:
        import re
        rx = re.escape(search.strip())
        q["$or"] = [{"bill_no": {"$regex": rx, "$options": "i"}}, {"customer_name": {"$regex": rx, "$options": "i"}}]
    rows = list(db["sales"].find(q).sort("created_at", -1))
    total = len(rows)
    page_size = max(1, min(int(page_size), 100))
    pages = max(1, -(-total // page_size))
    page = max(1, min(int(page), pages))
    sl = rows[(page - 1) * page_size: page * page_size]
    items = [{k: v for k, v in clean(r).items()} for r in sl]
    for r in items:
        r["item_count"] = len(r["items"])
        r.pop("items", None)
    return {"items": items, "total": total, "page": page, "pages": pages,
            "sum_total": r2(sum(r["total"] for r in rows if r["status"] == "completed"))}
