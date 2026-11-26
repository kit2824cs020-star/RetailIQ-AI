"""Daily per-product sales history built from real bills (completed only)."""
from __future__ import annotations
from datetime import date, timedelta
from app.services.utils import today


def product_series(db, business_id, lookback_days=730, until: date | None = None):
    """{product_id: {name, unit, first_date, daily:{iso: qty}}} — only days with sales are stored."""
    until = until or today()
    since = (until - timedelta(days=lookback_days)).isoformat()
    out: dict = {}
    for s in db["sales"].find({"business_id": business_id, "status": "completed", "date": {"$gte": since}}):
        for l in s["items"]:
            e = out.setdefault(l["product_id"], {"name": l["name"], "unit": l["unit"], "first_date": s["date"], "daily": {}})
            e["daily"][s["date"]] = e["daily"].get(s["date"], 0.0) + l["quantity"]
            if s["date"] < e["first_date"]:
                e["first_date"] = s["date"]
    return out


def store_start(db, business_id) -> date | None:
    s = db["sales"].find_one({"business_id": business_id, "status": "completed"}, sort=[("date", 1)])
    return date.fromisoformat(s["date"]) if s else None


def dense(daily: dict, start: date, end: date) -> list[float]:
    out, d = [], start
    while d <= end:
        out.append(float(daily.get(d.isoformat(), 0.0)))
        d += timedelta(days=1)
    return out


def recent_daily_mean(daily: dict, end: date, days: int = 28, start_floor: date | None = None) -> float:
    start = end - timedelta(days=days - 1)
    if start_floor and start < start_floor:
        start = start_floor
    n = (end - start).days + 1
    if n <= 0:
        return 0.0
    return sum(daily.get((start + timedelta(days=i)).isoformat(), 0.0) for i in range(n)) / n
