import re
from app import categories as cats
from app.security import hash_password, verify_password, create_token
from app.services import audit
from app.services.utils import ServiceError, new_id, now_iso, clean

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_password(pw: str):
    if len(pw or "") < 8:
        raise ServiceError(422, "Password must be at least 8 characters.")
    if not (re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        raise ServiceError(422, "Password must contain letters and numbers.")


def _session(db, user, business):
    token = create_token(user["_id"], business["_id"], user["role"], user.get("token_version", 0))
    return {"access_token": token, "token_type": "bearer", "user": public_user(user), "business": public_business(business)}


def public_user(u):
    return {"id": u["_id"], "name": u["name"], "email": u["email"], "phone": u.get("phone"), "role": u["role"],
            "business_id": u["business_id"]}


def public_business(b):
    cfg = cats.public_config(b["category"])
    return {"id": b["_id"], "name": b["name"], "category": b["category"], "category_label": cfg["label"],
            "address": b.get("address"), "owner_name": b.get("owner_name"), "phone": b.get("phone"),
            "settings": b.get("settings", {}), "branding": b.get("branding", {}), "config": cfg,
            "created_at": b.get("created_at")}


def register(db, p: dict):
    name = (p.get("business_name") or "").strip()
    owner = (p.get("owner_name") or "").strip()
    email = (p.get("email") or "").strip().lower()
    category = p.get("category")
    if not name:
        raise ServiceError(422, "Business / shop name is required.")
    if not owner:
        raise ServiceError(422, "Owner name is required.")
    if not EMAIL_RE.match(email):
        raise ServiceError(422, "Enter a valid email address.")
    if category not in cats.CATEGORIES:
        raise ServiceError(422, "Select a valid business category.")
    _check_password(p.get("password"))
    if db["users"].find_one({"email": email}):
        raise ServiceError(409, "An account with this email already exists.", "email_taken")
    bid, uid, now = new_id(), new_id(), now_iso()
    cfg = cats.get_category(category)
    business = {"_id": bid, "name": name, "category": category, "owner_name": owner,
                "address": (p.get("address") or "").strip(), "phone": (p.get("phone") or "").strip(),
                "settings": {"tax_rate": 0.0, "currency": "INR", "low_stock_days": 7, "expiry_warning_days": 30,
                             "receipt_footer": "Thank you! Visit again.", "gstin": ""},
                "branding": {"banner": cfg["banner"], "accent": cfg["accent"]}, "created_at": now}
    user = {"_id": uid, "business_id": bid, "name": owner, "email": email, "phone": (p.get("phone") or "").strip(),
            "password_hash": hash_password(p["password"]), "role": "owner", "token_version": 0, "created_at": now}
    db["businesses"].insert_one(business)
    try:
        db["users"].insert_one(user)
    except Exception:
        db["businesses"].delete_one({"_id": bid})
        raise ServiceError(409, "An account with this email already exists.", "email_taken")
    audit.log(db, bid, user, "register", "business", bid, {"category": category})
    return _session(db, user, business)


def login(db, email: str, password: str):
    u = db["users"].find_one({"email": (email or "").strip().lower()})
    # identical message for unknown user / bad password: no account enumeration
    if not u or not verify_password(password or "", u["password_hash"]):
        raise ServiceError(401, "Incorrect email or password.", "bad_credentials")
    b = db["businesses"].find_one({"_id": u["business_id"]})
    if not b:
        raise ServiceError(401, "Business account not found.")
    audit.log(db, b["_id"], u, "login", "user", u["_id"])
    return _session(db, u, b)


def authenticate(db, claims: dict):
    """Resolve JWT claims to (user, business); rejects revoked tokens (logout) and stale tenants."""
    u = db["users"].find_one({"_id": claims.get("sub")})
    if not u or u.get("business_id") != claims.get("bid") or u.get("token_version", 0) != claims.get("tv", 0):
        raise ServiceError(401, "Session is no longer valid. Please sign in again.", "token_revoked")
    b = db["businesses"].find_one({"_id": u["business_id"]})
    if not b:
        raise ServiceError(401, "Business account not found.")
    return u, b


def logout(db, user):
    db["users"].update_one({"_id": user["_id"]}, {"$inc": {"token_version": 1}})
    audit.log(db, user["business_id"], user, "logout", "user", user["_id"])


def create_staff(db, owner, business, p):
    email = (p.get("email") or "").strip().lower()
    if not EMAIL_RE.match(email):
        raise ServiceError(422, "Enter a valid email address.")
    if not (p.get("name") or "").strip():
        raise ServiceError(422, "Staff name is required.")
    _check_password(p.get("password"))
    if db["users"].find_one({"email": email}):
        raise ServiceError(409, "An account with this email already exists.", "email_taken")
    u = {"_id": new_id(), "business_id": business["_id"], "name": p["name"].strip(), "email": email,
         "phone": p.get("phone", ""), "password_hash": hash_password(p["password"]), "role": "staff",
         "token_version": 0, "created_at": now_iso()}
    db["users"].insert_one(u)
    audit.log(db, business["_id"], owner, "create_staff", "user", u["_id"])
    return public_user(u)


def list_users(db, business_id):
    return [public_user(u) for u in db["users"].find({"business_id": business_id}).sort("created_at", 1)]


def update_business(db, user, business, p):
    upd = {}
    for k in ("name", "address", "phone", "owner_name"):
        if k in p and p[k] is not None:
            v = str(p[k]).strip()
            if k == "name" and not v:
                raise ServiceError(422, "Business name cannot be empty.")
            upd[k] = v
    s = dict(business.get("settings", {}))
    for k, caster in (("tax_rate", float), ("low_stock_days", int), ("expiry_warning_days", int),
                      ("receipt_footer", str), ("gstin", str)):
        if p.get("settings") and k in p["settings"] and p["settings"][k] is not None:
            try:
                s[k] = caster(p["settings"][k])
            except (TypeError, ValueError):
                raise ServiceError(422, f"Invalid value for {k}.")
    if s.get("tax_rate", 0) < 0 or s.get("tax_rate", 0) > 100:
        raise ServiceError(422, "Tax rate must be between 0 and 100.")
    upd["settings"] = s
    db["businesses"].update_one({"_id": business["_id"]}, {"$set": upd})
    audit.log(db, business["_id"], user, "update_business", "business", business["_id"], {k: v for k, v in upd.items() if k != "settings"})
    return public_business(db["businesses"].find_one({"_id": business["_id"]}))
