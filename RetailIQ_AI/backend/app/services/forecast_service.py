"""30-day product demand forecasts.
Primary: the AI service (TFT / LSTM / XGBoost / baseline — whichever won the time-based evaluation).
Fallback (AI service unreachable or not enough history): a transparent statistical model
(weekday seasonality + damped trend) labelled `statistical-fallback`. Festival effects are applied
by festival_service ONLY where the model could not have learned them."""
from __future__ import annotations
import math
from datetime import date, timedelta
from app import config
from app.services import history, festival_service, audit
from app.services.utils import ServiceError, new_id, now_iso, today, r2, r4, clean, date_range

HORIZON = 30
MIN_DAYS_STAT = 14


def stat_forecast(values: list[float], last_date: date, horizon: int = HORIZON):
    """values: dense daily history ending at last_date. Returns list of (date, qty, low, high) or None."""
    n = len(values)
    if n < MIN_DAYS_STAT or sum(values) <= 0:
        return None
    w = values[-28:] if n >= 28 else values
    level = sum(w) / len(w)
    # weekday factors from up to 8 weeks, shrunk toward 1
    recent = values[-56:]
    base_idx = n - len(recent)
    sums, cnt = [0.0] * 7, [0] * 7
    for i, v in enumerate(recent):
        dow = (last_date - timedelta(days=n - 1 - (base_idx + i))).weekday()
        sums[dow] += v; cnt[dow] += 1
    mean_all = sum(recent) / len(recent)
    wd = []
    for k in range(7):
        if cnt[k] and mean_all > 0:
            raw = (sums[k] / cnt[k]) / mean_all
            s = cnt[k] / (cnt[k] + 3.0)
            wd.append(s * raw + (1 - s) * 1.0)
        else:
            wd.append(1.0)
    norm = sum(wd) / 7 or 1
    wd = [x / norm for x in wd]
    # damped trend on the last 14 vs previous 14 days
    slope = 0.0
    if n >= 28:
        slope = (sum(values[-14:]) / 14 - sum(values[-28:-14]) / 14) / 14 * 0.5
    # residual spread
    fit_res = []
    for i in range(max(0, n - 28), n):
        d = last_date - timedelta(days=n - 1 - i)
        fit_res.append(values[i] - level * wd[d.weekday()])
    sigma = math.sqrt(sum(x * x for x in fit_res) / max(len(fit_res), 1))
    out = []
    for h in range(1, horizon + 1):
        d = last_date + timedelta(days=h)
        trend = max(-0.3 * level, min(0.3 * level, slope * h))
        f = max(0.0, (level + trend) * wd[d.weekday()])
        out.append((d, f, max(0.0, f - 1.28 * sigma), f + 1.28 * sigma))
    return out


def _call_ai(path: str, payload: dict):
    import requests
    if not config.AI_SERVICE_URL:
        raise ServiceError(503, "AI service is not configured (set AI_SERVICE_URL).", "ai_unconfigured")
    try:
        r = requests.post(config.AI_SERVICE_URL + path, json=payload, timeout=config.AI_SERVICE_TIMEOUT)
    except Exception as e:
        raise ServiceError(503, f"AI service unreachable: {type(e).__name__}.", "ai_unreachable")
    if r.status_code >= 400:
        raise ServiceError(502, f"AI service error {r.status_code}: {r.text[:200]}", "ai_error")
    return r.json()


def _panel(db, business, series, end: date):
    start = min(date.fromisoformat(s["first_date"]) for s in series.values())
    days = list(date_range(start, end))
    fut = [end + timedelta(days=i) for i in range(1, HORIZON + 1)]
    flags = festival_service.calendar_flags(db, business, days + fut)
    pids = list(series.keys())
    return {"start": start.isoformat(), "end": end.isoformat(), "horizon": HORIZON,
            "products": [{"product_id": pid, "name": series[pid]["name"],
                          "values": history.dense(series[pid]["daily"], start, end)} for pid in pids],
            "festival_strength": flags}


def run(db, business, user, use_ai=True, model="auto"):
    bid = business["_id"]
    t = today()
    end = t - timedelta(days=1)     # only complete days
    series = history.product_series(db, bid, until=end)
    series = {pid: s for pid, s in series.items()
              if db["products"].find_one({"_id": pid, "business_id": bid, "active": {"$ne": False}})}
    if not series:
        raise ServiceError(409, "No sales history yet. Create some bills first, then generate forecasts.", "no_history")
    products = {p["_id"]: p for p in db["products"].find({"business_id": bid})}
    ai, ai_error, ai_meta = {}, None, None
    if use_ai and config.AI_SERVICE_URL:
        try:
            res = _call_ai("/forecast", {**_panel(db, business, series, end), "business_id": bid, "model": model})
            if res.get("status") == "ok":
                ai = {r["product_id"]: r for r in res["forecasts"]}
                ai_meta = {k: res.get(k) for k in ("model", "note", "evaluation_id", "trained_on_days")}
            else:
                ai_error = res.get("message") or "AI service returned no forecast."
        except ServiceError as e:
            ai_error = e.message
    elif use_ai:
        ai_error = "AI service not configured; using the statistical fallback."
    items = []
    festival_window_cache = {}
    for pid, s in series.items():
        p = products[pid]
        first = date.fromisoformat(s["first_date"])
        vals = history.dense(s["daily"], first, end)
        dates = [end + timedelta(days=i) for i in range(1, HORIZON + 1)]
        if pid in ai:
            r = ai[pid]
            rows = [(date.fromisoformat(x["date"]), x["qty"], x.get("low", x["qty"]), x.get("high", x["qty"])) for x in r["daily"]]
            method = ai_meta["model"] if ai_meta else "ai"
            learned = festival_service.festival_window_days(db, business, [first + timedelta(days=i) for i in range(len(vals))]) >= 3
        else:
            rows = stat_forecast(vals, end)
            method, learned = "statistical-fallback", False
            if rows is None:
                continue
        # explicit festival layer when the model could not have learned the effect
        applied = {}
        if not learned:
            mult, applied = festival_service.multipliers(db, business, p, s, [r[0] for r in rows], on=t)
            rows = [(d, q * mult[d], lo * mult[d], hi * mult[d]) for d, q, lo, hi in rows]
        daily = [{"date": d.isoformat(), "qty": r4(q), "low": r4(lo), "high": r4(hi)} for d, q, lo, hi in rows]
        recent = vals[-28:]
        mean = sum(recent) / len(recent)
        sd = math.sqrt(sum((x - mean) ** 2 for x in recent) / len(recent))
        items.append({"product_id": pid, "name": p["name"], "unit": p["unit"], "category": p.get("category"), "method": method,
                      "daily": daily, "total_30d": r4(sum(x["qty"] for x in daily)),
                      "avg_daily": r4(sum(x["qty"] for x in daily) / len(daily)), "recent_avg_daily": r4(mean),
                      "recent_std_daily": r4(sd), "history_days": len(vals), "festival_adjustments": applied,
                      "festival_layer_applied": bool(applied)})
    if not items:
        raise ServiceError(409, f"Need at least {MIN_DAYS_STAT} days of sales history for a product to forecast it.", "short_history")
    doc = {"_id": new_id(), "business_id": bid, "generated_at": now_iso(), "as_of": end.isoformat(), "horizon": HORIZON,
           "model": (ai_meta or {}).get("model") or "statistical-fallback",
           "model_note": (ai_meta or {}).get("note") or ("Weekday-seasonal level + damped trend (transparent statistical model)."),
           "ai_error": ai_error, "items": items, "evaluation_id": (ai_meta or {}).get("evaluation_id")}
    db["forecasts"].insert_one(doc)
    old = list(db["forecasts"].find({"business_id": bid}).sort("generated_at", -1))[5:]
    for o in old:
        db["forecasts"].delete_one({"_id": o["_id"]})
    audit.log(db, bid, user, "generate_forecast", "forecast", doc["_id"], {"model": doc["model"], "products": len(items)})
    return doc


def latest(db, business_id):
    docs = list(db["forecasts"].find({"business_id": business_id}).sort("generated_at", -1))
    return docs[0] if docs else None


def ensure(db, business, user, max_age_hours=24):
    """Latest forecast; auto-refresh cheaply (statistical) if missing or a stale statistical one."""
    f = latest(db, business["_id"])
    if f is None or f["as_of"] != (today() - timedelta(days=1)).isoformat() and f["model"] == "statistical-fallback":
        try:
            return run(db, business, user, use_ai=False)
        except ServiceError:
            return f
    return f


def public(doc, product_id=None, history_days=60, db=None, business_id=None):
    if not doc:
        return None
    d = clean({k: v for k, v in doc.items() if k != "items"})
    items = doc["items"]
    d["items"] = [clean({k: v for k, v in it.items() if k != "daily"}) for it in items]
    if product_id:
        it = next((x for x in items if x["product_id"] == product_id), None)
        if it:
            d["selected"] = clean(it)
            if db is not None:
                end = date.fromisoformat(doc["as_of"])
                s = history.product_series(db, business_id, until=end).get(product_id)
                start = end - timedelta(days=history_days - 1)
                d["selected"]["history"] = [{"date": x.isoformat(), "qty": r4((s or {"daily": {}})["daily"].get(x.isoformat(), 0))}
                                            for x in date_range(start, end)]
    return d


# ---- model evaluation (delegates to the AI service) ----------------------------
def run_evaluation(db, business, user, epochs=None):
    bid = business["_id"]
    end = today() - timedelta(days=1)
    series = history.product_series(db, bid, until=end)
    if not series:
        raise ServiceError(409, "No sales history yet.", "no_history")
    res = _call_ai("/evaluate", {**_panel(db, business, series, end), "business_id": bid, "epochs": epochs})
    doc = {"_id": new_id(), "business_id": bid, "created_at": now_iso(), "result": res}
    db["model_evaluations"].insert_one(doc)
    audit.log(db, bid, user, "run_model_evaluation", "evaluation", doc["_id"], {"best": res.get("best_model")})
    return {"id": doc["_id"], "created_at": doc["created_at"], **res}


def latest_evaluation(db, business_id):
    docs = list(db["model_evaluations"].find({"business_id": business_id}).sort("created_at", -1))
    if not docs:
        return None
    d = docs[0]
    return {"id": d["_id"], "created_at": d["created_at"], **d["result"]}
