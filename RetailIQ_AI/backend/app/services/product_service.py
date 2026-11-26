import re
from datetime import timedelta
from app import categories as cats
from app.services import audit, stock as stock_svc
from app.services.utils import (ServiceError, new_id, now_iso, today, parse_date, r2, r4, clean, norm_unit,
                                next_seq)

SORTABLE = {"name", "category", "stock", "selling_price", "cost_price", "updated_at", "created_at", "expiry_date", "min_stock"}


def flags(p: dict, business: dict, on=None) -> list[str]:
    """out_of_stock | low_stock | expired | expiring_soon"""
    on = on or today()
    warn = int((business.get("settings") or {}).get("expiry_warning_days", 30))
    out = []
    stock = p.get("stock", 0) or 0
    if stock <= 0:
        out.append("out_of_stock")
    elif stock <= (p.get("min_stock") or 0):
        out.append("low_stock")
    if p.get("expiry_date") and stock > 0:
        exp = parse_date(p["expiry_date"])
        if exp < on:
            out.append("expired")
        elif exp <= on + timedelta(days=warn):
            out.append("expiring_soon")
    return out


def decorate(p: dict, business: dict, on=None) -> dict:
    d = clean(p)
    d["flags"] = flags(p, business, on)
    d["stock_value"] = r2((p.get("stock") or 0) * (p.get("cost_price") or 0))
    d["retail_value"] = r2((p.get("stock") or 0) * (p.get("selling_price") or 0))
    if p.get("expiry_date"):
        d["days_to_expiry"] = (parse_date(p["expiry_date"]) - (on or today())).days
    return d


def _num(v, name, minimum=0.0, default=None):
    if v in (None, ""):
        if default is not None:
            return default
        raise ServiceError(422, f"{name} is required.")
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ServiceError(422, f"{name} must be a number.")
    if f < minimum:
        raise ServiceError(422, f"{name} cannot be less than {minimum:g}.")
    return f


def _normalise(db, business, p: dict, existing: dict | None = None) -> dict:
    cfg = cats.get_category(business["category"])
    out = {}
    name = (p.get("name", existing and existing.get("name")) or "").strip()
    if not name:
        raise ServiceError(422, "Product name is required.")
    out["name"] = name[:140]
    unit = norm_unit(p.get("unit", existing and existing.get("unit")) or cfg["default_unit"])
    if unit not in cfg["units"]:
        raise ServiceError(422, f"Unit '{unit}' is not available for {cfg['label']}. Allowed: {', '.join(cfg['units'])}.")
    out["unit"] = unit
    get = lambda k, d=None: p.get(k, (existing or {}).get(k, d))
    out["selling_price"] = r2(_num(get("selling_price"), "Selling price"))
    out["cost_price"] = r2(_num(get("cost_price", 0), "Purchase price", default=0.0))
    out["min_stock"] = r4(_num(get("min_stock", 0), "Minimum stock", default=0.0))
    out["max_stock"] = r4(_num(get("max_stock", 0), "Maximum stock", default=0.0))
    out["lead_time_days"] = int(_num(get("lead_time_days", 2), "Lead time", default=2))
    tr = get("tax_rate")
    out["tax_rate"] = None if tr in (None, "") else _num(tr, "Tax rate")
    if out["tax_rate"] is not None and out["tax_rate"] > 100:
        raise ServiceError(422, "Tax rate must be between 0 and 100.")
    out["category"] = (get("category") or "General").strip()
    out["barcode"] = (get("barcode") or "").strip() or None
    out["image_url"] = (get("image_url") or "").strip() or None
    out["notes"] = (get("notes") or "").strip()
    out["supplier_id"] = get("supplier_id") or None
    out["supplier_name"] = None
    if out["supplier_id"]:
        s = db["suppliers"].find_one({"_id": out["supplier_id"], "business_id": business["_id"]})
        if not s:
            raise ServiceError(422, "Selected supplier does not exist.")
        out["supplier_name"] = s["name"]
    out["shelf_id"] = get("shelf_id") or None
    out["shelf_name"] = None
    if out["shelf_id"]:
        sh = db["shelves"].find_one({"_id": out["shelf_id"], "business_id": business["_id"]})
        if not sh:
            raise ServiceError(422, "Selected shelf does not exist.")
        out["shelf_name"] = sh["name"]
    out["shelf_position"] = (get("shelf_position") or "").strip()
    if cfg["features"]["expiry"]:
        ed = parse_date(get("expiry_date"), "expiry date")
        out["expiry_date"] = ed.isoformat() if ed else None
    else:
        out["expiry_date"] = None
    out["attributes"] = cats.validate_attributes(business["category"], get("attributes", {}))
    out["active"] = bool(get("active", True))
    return out


def create(db, business, user, p: dict):
    bid = business["_id"]
    data = _normalise(db, business, p)
    stock = r4(_num(p.get("stock", 0), "Opening stock", default=0.0))
    sku = (p.get("sku") or "").strip().upper()
    if not sku:
        prefix = re.sub(r"[^A-Z0-9]", "", data["name"].upper())[:3].ljust(3, "X")
        sku = f"{prefix}-{next_seq(db, bid, 'sku'):05d}"
    if db["products"].find_one({"business_id": bid, "sku": sku}):
        raise ServiceError(409, f"SKU '{sku}' already exists.", "sku_taken")
    doc = {"_id": new_id(), "business_id": bid, "sku": sku, "stock": 0.0, "created_at": now_iso(),
           "updated_at": now_iso(), **data}
    try:
        db["products"].insert_one(doc)
    except Exception as e:  # unique index race
        raise ServiceError(409, f"SKU '{sku}' already exists.", "sku_taken") from e
    if stock > 0:
        after = stock_svc.add(db, bid, doc["_id"], stock)
        stock_svc.record_movement(db, bid, after, stock, "OPENING", "product", doc["_id"], sku, "Opening stock",
                                  user, after["stock"])
    audit.log(db, bid, user, "create_product", "product", doc["_id"], {"name": doc["name"], "opening_stock": stock})
    return decorate(db["products"].find_one({"_id": doc["_id"]}), business)


def update(db, business, user, product_id: str, p: dict):
    bid = business["_id"]
    cur = db["products"].find_one({"_id": product_id, "business_id": bid})
    if not cur:
        raise ServiceError(404, "Product not found.")
    data = _normalise(db, business, p, existing=cur)
    sku = cur["sku"]
    if p.get("sku") and p["sku"].strip().upper() != cur["sku"]:
        sku = p["sku"].strip().upper()
        if db["products"].find_one({"business_id": bid, "sku": sku}):
            raise ServiceError(409, f"SKU '{sku}' already exists.", "sku_taken")
    # stock is NOT editable here: use inventory adjustment so every change is in the ledger
    db["products"].update_one({"_id": product_id, "business_id": bid},
                              {"$set": {**data, "sku": sku, "updated_at": now_iso()}})
    audit.log(db, bid, user, "update_product", "product", product_id,
              {"changed": [k for k in data if data[k] != cur.get(k)]})
    return decorate(db["products"].find_one({"_id": product_id}), business)


def delete(db, business, user, product_id: str):
    bid = business["_id"]
    cur = db["products"].find_one({"_id": product_id, "business_id": bid})
    if not cur:
        raise ServiceError(404, "Product not found.")
    used = db["sales"].find_one({"business_id": bid, "items.product_id": product_id}) or \
        db["purchases"].find_one({"business_id": bid, "items.product_id": product_id})
    if used:
        # keep history intact: archive instead of hard delete
        db["products"].update_one({"_id": product_id}, {"$set": {"active": False, "updated_at": now_iso()}})
        audit.log(db, bid, user, "archive_product", "product", product_id, {"name": cur["name"]})
        return {"deleted": False, "archived": True,
                "message": "Product has billing/purchase history, so it was archived instead of deleted."}
    db["products"].delete_one({"_id": product_id, "business_id": bid})
    db["stock_movements"].delete_many({"business_id": bid, "product_id": product_id})
    audit.log(db, bid, user, "delete_product", "product", product_id, {"name": cur["name"]})
    return {"deleted": True, "archived": False}


def get(db, business, product_id):
    p = db["products"].find_one({"_id": product_id, "business_id": business["_id"]})
    if not p:
        raise ServiceError(404, "Product not found.")
    return decorate(p, business)


def list_products(db, business, search="", category=None, supplier_id=None, shelf_id=None, status=None,
                  sort="name", order="asc", page=1, page_size=20, include_inactive=False):
    q = {"business_id": business["_id"]}
    if not include_inactive:
        q["active"] = {"$ne": False}
    if category:
        q["category"] = category
    if supplier_id:
        q["supplier_id"] = supplier_id
    if shelf_id:
        q["shelf_id"] = shelf_id
    if search:
        rx = re.escape(search.strip())
        q["$or"] = [{"name": {"$regex": rx, "$options": "i"}}, {"sku": {"$regex": rx, "$options": "i"}},
                    {"barcode": {"$regex": rx, "$options": "i"}},
                    {"attributes.brand": {"$regex": rx, "$options": "i"}}]
    rows = [decorate(p, business) for p in db["products"].find(q)]
    if status:
        rows = [r for r in rows if status in r["flags"] or (status == "ok" and not r["flags"])]
    if sort not in SORTABLE:
        sort = "name"
    rows.sort(key=lambda r: ((r.get(sort) is None), (str(r.get(sort)).lower() if isinstance(r.get(sort), str) else (r.get(sort) or 0))),
              reverse=(order == "desc"))
    page_size = max(1, min(int(page_size), 200))
    total = len(rows)
    pages = max(1, -(-total // page_size))
    page = max(1, min(int(page), pages))
    return {"items": rows[(page - 1) * page_size: page * page_size], "total": total, "page": page, "pages": pages,
            "page_size": page_size}


def categories_in_use(db, business_id):
    cfg = cats.get_category((db["businesses"].find_one({"_id": business_id}) or {}).get("category"))
    used = {p.get("category") for p in db["products"].find({"business_id": business_id}) if p.get("category")}
    return sorted(used | set(cfg["suggested_categories"]))


# ---- suppliers ---------------------------------------------------------------
def supplier_create(db, business, user, p):
    name = (p.get("name") or "").strip()
    if not name:
        raise ServiceError(422, "Supplier name is required.")
    if db["suppliers"].find_one({"business_id": business["_id"], "name": {"$regex": "^" + re.escape(name) + "$", "$options": "i"}}):
        raise ServiceError(409, "A supplier with this name already exists.")
    s = {"_id": new_id(), "business_id": business["_id"], "name": name, "phone": (p.get("phone") or "").strip(),
         "email": (p.get("email") or "").strip(), "address": (p.get("address") or "").strip(),
         "gstin": (p.get("gstin") or "").strip(), "lead_time_days": int(p.get("lead_time_days") or 2),
         "notes": (p.get("notes") or "").strip(), "created_at": now_iso()}
    db["suppliers"].insert_one(s)
    audit.log(db, business["_id"], user, "create_supplier", "supplier", s["_id"], {"name": name})
    return clean(s)


def supplier_update(db, business, user, sid, p):
    cur = db["suppliers"].find_one({"_id": sid, "business_id": business["_id"]})
    if not cur:
        raise ServiceError(404, "Supplier not found.")
    upd = {k: (str(p[k]).strip() if k != "lead_time_days" else int(p[k] or 2)) for k in
           ("name", "phone", "email", "address", "gstin", "notes", "lead_time_days") if p.get(k) is not None}
    if "name" in upd and not upd["name"]:
        raise ServiceError(422, "Supplier name is required.")
    db["suppliers"].update_one({"_id": sid}, {"$set": upd})
    if "name" in upd:
        db["products"].update_many({"business_id": business["_id"], "supplier_id": sid}, {"$set": {"supplier_name": upd["name"]}})
    audit.log(db, business["_id"], user, "update_supplier", "supplier", sid)
    return clean(db["suppliers"].find_one({"_id": sid}))


def supplier_delete(db, business, user, sid):
    if not db["suppliers"].find_one({"_id": sid, "business_id": business["_id"]}):
        raise ServiceError(404, "Supplier not found.")
    if db["purchases"].find_one({"business_id": business["_id"], "supplier_id": sid}):
        raise ServiceError(409, "Supplier has purchase history and cannot be deleted.")
    db["suppliers"].delete_one({"_id": sid, "business_id": business["_id"]})
    db["products"].update_many({"business_id": business["_id"], "supplier_id": sid}, {"$set": {"supplier_id": None, "supplier_name": None}})
    audit.log(db, business["_id"], user, "delete_supplier", "supplier", sid)
    return {"deleted": True}


def supplier_list(db, business_id):
    out = []
    for s in db["suppliers"].find({"business_id": business_id}).sort("name", 1):
        ps = list(db["purchases"].find({"business_id": business_id, "supplier_id": s["_id"], "status": "received"}))
        d = clean(s)
        d["purchase_count"] = len(ps)
        d["total_purchased"] = r2(sum(x["total"] for x in ps))
        d["product_count"] = db["products"].count_documents({"business_id": business_id, "supplier_id": s["_id"]})
        out.append(d)
    return out


# ---- shelves -----------------------------------------------------------------
def shelf_create(db, business, user, p):
    name = (p.get("name") or "").strip()
    if not name:
        raise ServiceError(422, "Shelf name is required.")
    if db["shelves"].find_one({"business_id": business["_id"], "name": name}):
        raise ServiceError(409, "A shelf with this name already exists.")
    s = {"_id": new_id(), "business_id": business["_id"], "name": name, "location": (p.get("location") or "").strip(),
         "notes": (p.get("notes") or "").strip(), "capacity": _num(p.get("capacity", 0), "Capacity", default=0.0),
         "created_at": now_iso()}
    db["shelves"].insert_one(s)
    audit.log(db, business["_id"], user, "create_shelf", "shelf", s["_id"], {"name": name})
    return clean(s)


def shelf_update(db, business, user, sid, p):
    cur = db["shelves"].find_one({"_id": sid, "business_id": business["_id"]})
    if not cur:
        raise ServiceError(404, "Shelf not found.")
    upd = {}
    if p.get("name") is not None:
        n = p["name"].strip()
        if not n:
            raise ServiceError(422, "Shelf name is required.")
        if n != cur["name"] and db["shelves"].find_one({"business_id": business["_id"], "name": n}):
            raise ServiceError(409, "A shelf with this name already exists.")
        upd["name"] = n
    for k in ("location", "notes"):
        if p.get(k) is not None:
            upd[k] = p[k].strip()
    if p.get("capacity") is not None:
        upd["capacity"] = _num(p["capacity"], "Capacity")
    db["shelves"].update_one({"_id": sid}, {"$set": upd})
    if "name" in upd:
        db["products"].update_many({"business_id": business["_id"], "shelf_id": sid}, {"$set": {"shelf_name": upd["name"]}})
    audit.log(db, business["_id"], user, "update_shelf", "shelf", sid)
    return clean(db["shelves"].find_one({"_id": sid}))


def shelf_delete(db, business, user, sid):
    if not db["shelves"].find_one({"_id": sid, "business_id": business["_id"]}):
        raise ServiceError(404, "Shelf not found.")
    n = db["products"].update_many({"business_id": business["_id"], "shelf_id": sid},
                                   {"$set": {"shelf_id": None, "shelf_name": None, "shelf_position": ""}}).modified_count
    db["shelves"].delete_one({"_id": sid, "business_id": business["_id"]})
    audit.log(db, business["_id"], user, "delete_shelf", "shelf", sid, {"products_unassigned": n})
    return {"deleted": True, "products_unassigned": n}


def shelf_assign(db, business, user, product_id, shelf_id, position=""):
    """Assign or relocate a product (shelf_id=None unassigns)."""
    p = db["products"].find_one({"_id": product_id, "business_id": business["_id"]})
    if not p:
        raise ServiceError(404, "Product not found.")
    name = None
    if shelf_id:
        sh = db["shelves"].find_one({"_id": shelf_id, "business_id": business["_id"]})
        if not sh:
            raise ServiceError(404, "Shelf not found.")
        name = sh["name"]
    db["products"].update_one({"_id": product_id}, {"$set": {"shelf_id": shelf_id, "shelf_name": name,
                                                             "shelf_position": position or "", "updated_at": now_iso()}})
    audit.log(db, business["_id"], user, "move_product", "product", product_id,
              {"from": p.get("shelf_name"), "to": name})
    return decorate(db["products"].find_one({"_id": product_id}), business)


def shelf_overview(db, business):
    bid = business["_id"]
    prods = [decorate(p, business) for p in db["products"].find({"business_id": bid, "active": {"$ne": False}})]
    shelves = {s["_id"]: {**clean(s), "products": [], "total_units": 0.0, "total_value": 0.0, "low_stock_count": 0}
               for s in db["shelves"].find({"business_id": bid}).sort("name", 1)}
    unassigned = {"id": None, "name": "Unassigned", "location": "", "products": [], "total_units": 0.0,
                  "total_value": 0.0, "low_stock_count": 0}
    for p in sorted(prods, key=lambda x: x["name"].lower()):
        tgt = shelves.get(p.get("shelf_id")) or unassigned
        tgt["products"].append({k: p.get(k) for k in ("id", "name", "sku", "unit", "stock", "min_stock", "flags",
                                                      "shelf_position", "stock_value", "image_url", "category")})
        tgt["total_units"] = r4(tgt["total_units"] + p["stock"])
        tgt["total_value"] = r2(tgt["total_value"] + p["stock_value"])
        if "low_stock" in p["flags"] or "out_of_stock" in p["flags"]:
            tgt["low_stock_count"] += 1
    return {"shelves": list(shelves.values()), "unassigned": unassigned}
