"""Festival & seasonal demand signals.

Honesty rules baked in:
 * `baseline_daily` is ACTUAL recent sales. Everything else is labelled ESTIMATE.
 * uplift_source = 'observed'   -> measured from this shop's sales around the same festival in earlier years
                 = 'assumption' -> planning prior from data/festivals.json (NOT measured)
 * Only products whose name/category match the festival's keywords get an uplift."""
from __future__ import annotations
import json
import math
from datetime import date, timedelta
from pathlib import Path
from app import categories as cats
from app.services import history, audit
from app.services.purchase_service import incoming_by_product
from app.services.utils import ServiceError, new_id, now_iso, today, parse_date, r2, r4, clean

_DATA = Path(__file__).resolve().parents[1] / "data" / "festivals.json"
FAMILY_ALIASES = {"footwear": ["fashion", "footwear"]}


def _load():
    with open(_DATA, encoding="utf-8") as f:
        return json.load(f)


def families_for(business_category: str) -> list[str]:
    fam = cats.get_category(business_category)["family"]
    return FAMILY_ALIASES.get(business_category, [fam])


def occurrences(db, business, years_back=True):
    """Flatten the built-in calendar + the shop's own festivals into dated occurrences."""
    data = _load()
    fams = families_for(business["category"])
    occ = []
    for f in data["festivals"]:
        rules = [f["demand"][x] for x in fams if x in f["demand"]]
        kw = sorted({k for r in rules for k in r["keywords"]})
        up = max([r["uplift"] for r in rules], default=0.0)
        for d in f["dates"]:
            occ.append({**{k: f[k] for k in ("id", "name", "type", "region", "approx", "before", "after", "shape", "image", "description")},
                        "date": d, "keywords": kw, "prior_uplift": up, "custom": False})
    for c in db["custom_festivals"].find({"business_id": business["_id"]}):
        occ.append({"id": c["_id"], "name": c["name"], "type": "custom", "region": "Custom", "approx": False,
                    "before": c.get("before", 3), "after": c.get("after", 1), "shape": "peak", "image": "generic",
                    "description": c.get("notes") or "Added by you.", "date": c["date"], "keywords": c.get("keywords", []),
                    "prior_uplift": c.get("uplift", 0.3), "custom": True})
    return sorted(occ, key=lambda o: o["date"])


def weight(o, d: date) -> float:
    """0..1 intensity of a festival's effect on day d."""
    fd = date.fromisoformat(o["date"])
    off = (d - fd).days
    if o["shape"] == "flat":
        return 1.0 if 0 <= off <= o["after"] else 0.0
    if -o["before"] <= off <= 0:
        return 0.25 + 0.75 * (1 + off / max(o["before"], 1))   # ramps 0.25 -> 1 into the festival
    if 0 < off <= o["after"]:
        return max(0.0, 1 - off / (o["after"] + 1))
    return 0.0


def matches(product, o) -> bool:
    hay = " ".join([product.get("name", ""), product.get("category", ""),
                    (product.get("attributes") or {}).get("brand", "") or ""]).lower()
    return any(k in hay for k in o["keywords"])


def observed_uplift(daily: dict, first_date: date, o, on: date):
    """Measured uplift for one product around one PAST occurrence, or None if data is insufficient."""
    fd = date.fromisoformat(o["date"])
    w_start, w_end = fd - timedelta(days=o["before"]), fd + timedelta(days=o["after"])
    if w_end >= on or w_start < first_date + timedelta(days=36):
        return None
    base_end, base_start = w_start - timedelta(days=8), w_start - timedelta(days=35)
    if base_start < first_date:
        return None
    win = history.dense(daily, w_start, w_end)
    base = history.dense(daily, base_start, base_end)
    bm = sum(base) / len(base)
    if bm <= 0:
        return None
    return sum(win) / len(win) / bm - 1


def product_uplift(product, series, o, on):
    """(uplift, source, n_obs) for a product & festival (any date of that festival id)."""
    obs = []
    if series:
        first = date.fromisoformat(series["first_date"])
        for past in [x for x in PAST_CACHE.get(o["id"], [])]:
            u = observed_uplift(series["daily"], first, past, on)
            if u is not None:
                obs.append(u)
    if obs:
        return max(-0.5, min(3.0, sum(obs) / len(obs))), "observed", len(obs)
    return o["prior_uplift"], "assumption", 0


PAST_CACHE: dict = {}


def _index_past(occ, on):
    PAST_CACHE.clear()
    for o in occ:
        if date.fromisoformat(o["date"]) + timedelta(days=o["after"]) < on:
            PAST_CACHE.setdefault(o["id"], []).append(o)


def upcoming(db, business, on: date | None = None, horizon_days: int = 120, include_products=True):
    on = on or today()
    bid = business["_id"]
    occ = occurrences(db, business)
    _index_past(occ, on)
    series = history.product_series(db, bid, until=on)
    prods = [p for p in db["products"].find({"business_id": bid, "active": {"$ne": False}})]
    incoming = incoming_by_product(db, bid)
    out = []
    for o in occ:
        fd = date.fromisoformat(o["date"])
        ws, we = fd - timedelta(days=o["before"]), fd + timedelta(days=o["after"])
        if we < on or ws > on + timedelta(days=horizon_days):
            continue
        item = {k: o[k] for k in ("id", "name", "type", "region", "approx", "description", "date", "custom")}
        item.update({"days_until": (fd - on).days, "window_start": ws.isoformat(), "window_end": we.isoformat(),
                     "status": "in_window" if ws <= on <= we else "upcoming",
                     "image_url": f"/assets/festivals/{o['image']}.svg",
                     "date_note": "Approximate date — confirm with a Tamil panchangam" if o["approx"] else None})
        pl = []
        if include_products:
            remaining_days = [max(ws, on) + timedelta(days=i) for i in range((we - max(ws, on)).days + 1)]
            for p in prods:
                if not matches(p, o):
                    continue
                s = series.get(p["_id"])
                up, src, n = product_uplift(p, s, o, on)
                base = history.recent_daily_mean(s["daily"], on - timedelta(days=1), 28,
                                                 date.fromisoformat(s["first_date"])) if s else 0.0
                extra = sum(base * up * weight(o, d) for d in remaining_days)
                total = sum(base * (1 + up * weight(o, d)) for d in remaining_days)
                inc = incoming.get(p["_id"], 0)
                pl.append({"product_id": p["_id"], "name": p["name"], "unit": p["unit"], "stock": p.get("stock", 0),
                           "baseline_daily": r4(base), "uplift_pct": round(up * 100), "uplift_source": src,
                           "observations": n, "est_extra_units": r4(extra), "est_window_demand": r4(total),
                           "incoming": r4(inc),
                           "suggested_extra_units": _ceil_unit(max(0.0, total - p.get("stock", 0) - inc), p["unit"]) if base > 0 else 0,
                           "has_sales_history": base > 0})
            pl.sort(key=lambda x: (-x["suggested_extra_units"], -x["est_extra_units"]))
        item["products"] = pl
        item["product_count"] = len(pl)
        item["total_suggested_extra"] = r2(sum(x["suggested_extra_units"] for x in pl))
        out.append(item)
    return {"as_of": on.isoformat(), "festivals": out,
            "disclaimer": "Baseline demand is your actual recent sales. Uplift is an ESTIMATE: 'observed' = measured from your own past sales around this festival; 'assumption' = planning prior (not measured). Products without recent sales get no quantity estimate."}


def _ceil_unit(q, unit):
    return float(math.ceil(q - 1e-9)) if unit in ("pcs", "pair", "packet", "bottle", "box", "set", "strip", "dozen") else round(q, 1)


def multipliers(db, business, product, series, dates: list[date], on: date | None = None):
    """Per-date festival multipliers for one product (used by forecasting). Also returns the
    festivals applied so the UI can explain them."""
    on = on or today()
    occ = occurrences(db, business)
    _index_past(occ, on)
    mult = {d: 1.0 for d in dates}
    applied = {}
    lo, hi = min(dates), max(dates)
    for o in occ:
        fd = date.fromisoformat(o["date"])
        if fd + timedelta(days=o["after"]) < lo or fd - timedelta(days=o["before"]) > hi or not matches(product, o):
            continue
        up, src, _ = product_uplift(product, series, o, on)
        for d in dates:
            w = weight(o, d)
            if w > 0:
                mult[d] *= 1 + up * w
                applied[o["name"]] = {"uplift_pct": round(up * 100), "source": src}
    return mult, applied


def festival_window_days(db, business, series_dates: list[date]) -> int:
    """How many days of a product's history fall inside any festival window (0 => a learned model
    cannot have seen a festival effect, so the explicit festival layer must be applied)."""
    occ = occurrences(db, business)
    n = 0
    for d in series_dates:
        if any(weight(o, d) > 0 for o in occ):
            n += 1
    return n


def calendar_flags(db, business, dates: list[date]) -> list[dict]:
    """Calendar-level festival intensity (0..1 max over festivals) — a KNOWN-FUTURE input for the AI models."""
    occ = occurrences(db, business)
    out = []
    for d in dates:
        w = max([weight(o, d) for o in occ] or [0.0])
        out.append({"date": d.isoformat(), "festival_strength": round(w, 3)})
    return out


# ---- custom festivals ---------------------------------------------------------
def custom_add(db, business, user, p):
    name = (p.get("name") or "").strip()
    d = parse_date(p.get("date"))
    if not name or not d:
        raise ServiceError(422, "Festival name and date are required.")
    kws = [k.strip().lower() for k in (p.get("keywords") or "").split(",")] if isinstance(p.get("keywords"), str) else \
        [str(k).strip().lower() for k in (p.get("keywords") or [])]
    kws = [k for k in kws if k]
    if not kws:
        raise ServiceError(422, "Add at least one product keyword (e.g. 'sweet, sugar').")
    try:
        uplift = float(p.get("uplift_pct", 30)) / 100
    except (TypeError, ValueError):
        raise ServiceError(422, "Uplift must be a number.")
    doc = {"_id": new_id(), "business_id": business["_id"], "name": name, "date": d.isoformat(),
           "before": int(p.get("before", 3)), "after": int(p.get("after", 1)), "keywords": kws, "uplift": uplift,
           "notes": (p.get("notes") or "").strip(), "created_at": now_iso()}
    db["custom_festivals"].insert_one(doc)
    audit.log(db, business["_id"], user, "add_festival", "festival", doc["_id"], {"name": name})
    return clean(doc)


def custom_delete(db, business, user, fid):
    r = db["custom_festivals"].delete_one({"_id": fid, "business_id": business["_id"]})
    if not r.deleted_count:
        raise ServiceError(404, "Custom festival not found.")
    return {"deleted": True}
