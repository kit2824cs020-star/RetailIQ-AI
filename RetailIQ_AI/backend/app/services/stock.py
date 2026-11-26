"""Single place where product stock changes. Every change = guarded atomic update + ledger row."""
from app.services.utils import (ServiceError, new_id, now_iso, r4, today, AFTER)


def record_movement(db, business_id, product, qty_change, mtype, ref_type=None, ref_id=None, ref_no=None,
                    note=None, user=None, balance_after=None, when_date=None, created_at=None):
    db["stock_movements"].insert_one({
        "_id": new_id(), "business_id": business_id, "product_id": product["_id"],
        "product_name": product["name"], "sku": product.get("sku"), "type": mtype,
        "qty_change": r4(qty_change), "unit": product.get("unit"),
        "balance_after": r4(balance_after if balance_after is not None else product.get("stock", 0)),
        "ref_type": ref_type, "ref_id": ref_id, "ref_no": ref_no, "note": note,
        "user_name": (user or {}).get("name"),
        "date": (when_date or today()).isoformat(), "created_at": created_at or now_iso()})


def deduct(db, business_id, product_id, qty):
    """Atomically subtract qty if (and only if) enough stock exists. Returns updated doc or None."""
    return db["products"].find_one_and_update(
        {"_id": product_id, "business_id": business_id, "stock": {"$gte": qty - 1e-9}},
        {"$inc": {"stock": -qty}, "$set": {"updated_at": now_iso()}}, return_document=AFTER)


def add(db, business_id, product_id, qty):
    doc = db["products"].find_one_and_update(
        {"_id": product_id, "business_id": business_id},
        {"$inc": {"stock": qty}, "$set": {"updated_at": now_iso()}}, return_document=AFTER)
    if doc is None:
        raise ServiceError(404, "Product not found.")
    return doc


def fix_float(db, business_id, product_id):
    """Snap float dust (e.g. 1e-12) to 0 / 4dp after arithmetic."""
    p = db["products"].find_one({"_id": product_id, "business_id": business_id})
    if p and p.get("stock") != r4(p.get("stock", 0)):
        db["products"].update_one({"_id": product_id}, {"$set": {"stock": r4(p["stock"])}})
