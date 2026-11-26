from __future__ import annotations
from datetime import timedelta
from app.services import audit, stock as stock_svc
from app.services.product_service import decorate
from app.services.utils import ServiceError, now_iso, today, r2, r4, clean, parse_date


def adjust(db, business, user, product_id, new_stock=None, delta=None, reason="correction", note=""):
    """Manual correction (damage, recount, opening balance). Always ledgered + audited."""
    bid = business["_id"]
    p = db["products"].find_one({"_id": product_id, "business_id": bid})
    if not p:
        raise ServiceError(404, "Product not found.")
    if reason not in ("recount", "damage", "expired", "theft", "correction", "return", "opening"):
        raise ServiceError(422, "Invalid adjustment reason.")
    if new_stock is not None and new_stock != "":
        try:
            target = float(new_stock)
        except (TypeError, ValueError):
            raise ServiceError(422, "Stock must be a number.")
        if target < 0:
            raise ServiceError(422, "Stock cannot be negative.")
        change = r4(target - (p.get("stock") or 0))
    elif delta not in (None, ""):
        change = r4(float(delta))
    else:
        raise ServiceError(422, "Provide new_stock or delta.")
    if change == 0:
        return decorate(p, business)
    if change < 0:
        after = stock_svc.deduct(db, bid, product_id, -change)
        if after is None:
            raise ServiceError(409, "Adjustment would make stock negative.")
    else:
        after = stock_svc.add(db, bid, product_id, change)
    stock_svc.record_movement(db, bid, after, change, "ADJUSTMENT", "adjustment", None, None,
                              f"{reason}: {note}".strip(": "), user, after["stock"])
    stock_svc.fix_float(db, bid, product_id)
    audit.log(db, bid, user, "adjust_stock", "product", product_id,
              {"change": change, "reason": reason, "note": note, "before": p.get("stock"), "after": after["stock"]})
    return decorate(db["products"].find_one({"_id": product_id}), business)


def movements(db, business, product_id=None, mtype=None, date_from=None, date_to=None, page=1, page_size=30):
    q = {"business_id": business["_id"]}
    if product_id:
        q["product_id"] = product_id
    if mtype:
        q["type"] = mtype
    if date_from or date_to:
        q["date"] = {}
        if date_from:
            q["date"]["$gte"] = parse_date(date_from).isoformat()
        if date_to:
            q["date"]["$lte"] = parse_date(date_to).isoformat()
    rows = list(db["stock_movements"].find(q).sort("created_at", -1))
    total = len(rows)
    page_size = max(1, min(int(page_size), 200))
    pages = max(1, -(-total // page_size))
    page = max(1, min(int(page), pages))
    return {"items": clean(rows[(page - 1) * page_size: page * page_size]), "total": total, "page": page, "pages": pages}


def summary(db, business):
    """Valuation + alert lists, computed from live product documents."""
    bid = business["_id"]
    prods = [decorate(p, business) for p in db["products"].find({"business_id": bid, "active": {"$ne": False}})]
    low = [p for p in prods if "low_stock" in p["flags"]]
    out = [p for p in prods if "out_of_stock" in p["flags"]]
    exp_soon = sorted([p for p in prods if "expiring_soon" in p["flags"]], key=lambda p: p["expiry_date"])
    expired = sorted([p for p in prods if "expired" in p["flags"]], key=lambda p: p["expiry_date"])
    slim = lambda lst: [{k: p.get(k) for k in ("id", "name", "sku", "unit", "stock", "min_stock", "expiry_date",
                                               "days_to_expiry", "stock_value", "category", "supplier_name",
                                               "shelf_name", "image_url")} for p in lst]
    by_cat: dict = {}
    for p in prods:
        c = by_cat.setdefault(p.get("category") or "Uncategorised", {"category": p.get("category") or "Uncategorised",
                                                                    "products": 0, "units": 0.0, "cost_value": 0.0, "retail_value": 0.0})
        c["products"] += 1
        c["units"] = r4(c["units"] + p["stock"])
        c["cost_value"] = r2(c["cost_value"] + p["stock_value"])
        c["retail_value"] = r2(c["retail_value"] + p["retail_value"])
    cost = r2(sum(p["stock_value"] for p in prods))
    retail = r2(sum(p["retail_value"] for p in prods))
    at_risk_value = r2(sum(p["stock_value"] for p in exp_soon + expired))
    return {"total_products": len(prods), "total_units": r4(sum(p["stock"] for p in prods)),
            "cost_value": cost, "retail_value": retail, "potential_margin": r2(retail - cost),
            "low_stock_count": len(low), "out_of_stock_count": len(out), "expiring_count": len(exp_soon),
            "expired_count": len(expired), "expiry_risk_value": at_risk_value,
            "low_stock": slim(low), "out_of_stock": slim(out), "expiring_soon": slim(exp_soon), "expired": slim(expired),
            "by_category": sorted(by_cat.values(), key=lambda c: -c["cost_value"])}
