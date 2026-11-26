"""Small shared helpers + the service-layer error type."""
from __future__ import annotations
import math
import uuid
from datetime import date, datetime, timedelta, timezone
from app import config


class ServiceError(Exception):
    """Raised by services; routes translate it into a consistent JSON error."""

    def __init__(self, status: int, message: str, code: str | None = None, details=None):
        super().__init__(message)
        self.status, self.message, self.code, self.details = status, message, code, details


def _tz():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(config.TIMEZONE)
    except Exception:
        return timezone(timedelta(hours=5, minutes=30))


def now_dt() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return now_dt().isoformat(timespec="seconds")


def today() -> date:
    """Business 'today' in the shop's timezone (not UTC)."""
    return datetime.now(_tz()).date()


def to_local_date(dt: datetime) -> date:
    return dt.astimezone(_tz()).date()


def new_id() -> str:
    return uuid.uuid4().hex


def r2(x) -> float:
    return round(float(x or 0) + 0.0, 2)


def r4(x) -> float:
    return round(float(x or 0) + 0.0, 4)


def parse_date(s, field: str = "date") -> date | None:
    if s in (None, ""):
        return None
    if isinstance(s, date):
        return s
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        raise ServiceError(422, f"Invalid {field}: '{s}'. Use YYYY-MM-DD.")


def iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def clean(doc):
    """Make a Mongo document JSON-friendly: _id -> id, drop internals, recurse."""
    if isinstance(doc, list):
        return [clean(x) for x in doc]
    if isinstance(doc, dict):
        out = {}
        for k, v in doc.items():
            if k == "_id":
                out["id"] = str(v)
            elif k in ("password_hash",):
                continue
            else:
                out[k] = clean(v)
        return out
    if isinstance(doc, (datetime, date)):
        return doc.isoformat()
    if isinstance(doc, float) and (math.isnan(doc) or math.isinf(doc)):
        return None
    return doc


def date_range(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


# ---- unit handling -------------------------------------------------------
UNIT_FAMILIES = {
    "kg": ("mass", 1000.0), "g": ("mass", 1.0),
    "l": ("volume", 1000.0), "ml": ("volume", 1.0),
}
ALL_UNITS = ["pcs", "packet", "bottle", "box", "dozen", "pair", "set", "meter", "strip", "kg", "g", "l", "ml"]
UNIT_ALIASES = {
    "piece": "pcs", "pieces": "pcs", "pc": "pcs", "nos": "pcs", "no": "pcs", "count": "pcs", "ct": "pcs",
    "pkt": "packet", "pkts": "packet", "packets": "packet", "pack": "packet", "packs": "packet",
    "btl": "bottle", "bottles": "bottle",
    "kgs": "kg", "kilo": "kg", "kilogram": "kg", "kilograms": "kg", "kilos": "kg",
    "gm": "g", "gms": "g", "gram": "g", "grams": "g", "gr": "g",
    "ltr": "l", "ltrs": "l", "lt": "l", "liter": "l", "litre": "l", "liters": "l", "litres": "l",
    "mls": "ml", "millilitre": "ml", "milliliter": "ml",
    "boxes": "box", "dozens": "dozen", "dz": "dozen", "pairs": "pair", "sets": "set",
    "mtr": "meter", "m": "meter", "meters": "meter", "metre": "meter", "strips": "strip",
}


def norm_unit(u: str | None) -> str | None:
    if not u:
        return None
    u = str(u).strip().lower().rstrip(".")
    return UNIT_ALIASES.get(u, u)


def convert_qty(qty: float, from_unit: str | None, to_unit: str) -> float:
    """Convert within a unit family (kg<->g, l<->ml). Same unit/None passes through."""
    f, t = norm_unit(from_unit), norm_unit(to_unit)
    if not f or f == t:
        return float(qty)
    if f in UNIT_FAMILIES and t in UNIT_FAMILIES and UNIT_FAMILIES[f][0] == UNIT_FAMILIES[t][0]:
        return float(qty) * UNIT_FAMILIES[f][1] / UNIT_FAMILIES[t][1]
    raise ServiceError(422, f"Cannot convert {f} to {t}. Enter the quantity in {t}.")


AFTER = True  # == pymongo.ReturnDocument.AFTER (kept here so services stay driver-agnostic)


def next_seq(db, business_id: str, name: str) -> int:
    """Atomic per-business counter (bill numbers, PO numbers)."""
    doc = db["counters"].find_one_and_update(
        {"business_id": business_id, "name": name}, {"$inc": {"value": 1}},
        upsert=True, return_document=AFTER)
    return int(doc["value"])
