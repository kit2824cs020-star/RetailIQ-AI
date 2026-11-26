"""BUY TODAY + stockout risk. Inputs: forecast, live stock, supplier lead time, safety stock,
open purchase orders and near-expiry stock. Every number shown to the user is computed here."""
from __future__ import annotations
import math
from datetime import date, timedelta
from app.services import forecast_service
from app.services.purchase_service import incoming_by_product
from app.services.utils import today, parse_date, r2, r4

Z = 1.65            # 95 % service level
REVIEW_DAYS = 7     # how many days of cover to buy beyond the lead time
WHOLE_UNITS = ("pcs", "pair", "packet", "bottle", "box", "set", "strip", "dozen")


def _round_qty(q, unit):
    return float(math.ceil(q - 1e-9)) if unit in WHOLE_UNITS else round(math.ceil(q * 10 - 1e-9) / 10, 1)


def _stockout_day(daily_qty: list[float], stock: float):
    """1-based day index when cumulative demand first reaches stock, else None (within horizon)."""
    cum = 0.0
    for i, q in enumerate(daily_qty, 1):
        cum += q
        if cum >= stock - 1e-9:
            return i
    return None


def compute(db, business, user=None, forecast_doc=None):
    bid = business["_id"]
    t = today()
    fdoc = forecast_doc or forecast_service.ensure(db, business, user)
    fmap = {it["product_id"]: it for it in (fdoc["items"] if fdoc else [])}
    incoming = incoming_by_product(db, bid)
    buy, risks, sufficient = [], [], 0
    for p in db["products"].find({"business_id": bid, "active": {"$ne": False}}):
        stock = max(p.get("stock") or 0, 0)
        unit = p["unit"]
        lead = int(p.get("lead_time_days") or 2)
        inc = incoming.get(p["_id"], 0)
        f = fmap.get(p["_id"])
        exp = parse_date(p.get("expiry_date")) if p.get("expiry_date") else None
        base = {"product_id": p["_id"], "name": p["name"], "unit": unit, "category": p.get("category"),
                "supplier_id": p.get("supplier_id"), "supplier_name": p.get("supplier_name"), "stock": r4(stock),
                "min_stock": p.get("min_stock", 0), "incoming": r4(inc), "lead_time_days": lead,
                "cost_price": p.get("cost_price", 0), "image_url": p.get("image_url")}
        if f is None:
            # no forecastable history: fall back to the shop's own minimum-stock rule (and say so)
            ms = p.get("min_stock") or 0
            if ms > 0 and stock + inc <= ms:
                qty = _round_qty(max((p.get("max_stock") or ms * 2) - stock - inc, ms - stock - inc + 1), unit)
                buy.append({**base, "basis": "min_stock_rule", "urgency": "critical" if stock <= 0 else "medium",
                            "recommended_qty": qty, "est_cost": r2(qty * (p.get("cost_price") or 0)),
                            "days_to_stockout": None, "stockout_date": None,
                            "reason": f"No sales history to forecast; stock {r4(stock):g} {unit} is at/below your minimum {ms:g}."})
            else:
                sufficient += 1
            continue
        daily = [x["qty"] for x in f["daily"]]
        avg = sum(daily) / len(daily)
        sigma = f.get("recent_std_daily", 0)
        days_left_exp = (exp - t).days if exp else None
        expired = exp is not None and exp < t
        surplus_exp = 0.0
        if exp is not None and days_left_exp <= len(daily):
            sellable = sum(daily[:max(days_left_exp, 0)])
            surplus_exp = max(0.0, stock - sellable) if not expired else stock
        usable = max(stock - surplus_exp, 0.0)
        position = usable + inc
        d_lead = sum(daily[:lead])
        cover = lead + REVIEW_DAYS
        d_cover = sum(daily[:cover])
        safety = Z * sigma * math.sqrt(max(lead, 1))
        reorder_point = max(d_lead + safety, p.get("min_stock") or 0)
        target = max(d_cover + safety, (p.get("min_stock") or 0) * 1.0)
        so_day = _stockout_day(daily, stock) if stock > 0 else 0
        so_date = (t + timedelta(days=so_day - 1)).isoformat() if so_day else (t.isoformat() if stock <= 0 else None)
        cover_days = round(stock / avg, 1) if avg > 0 else None
        row = {**base, "basis": "forecast", "forecast_method": f["method"], "avg_daily_forecast": r4(avg),
               "forecast_7d": r4(sum(daily[:7])), "forecast_30d": r4(sum(daily)), "safety_stock": r4(safety),
               "reorder_point": r4(reorder_point), "target_stock": r4(target), "usable_stock": r4(usable),
               "near_expiry_surplus": r4(surplus_exp), "days_of_cover": cover_days,
               "days_to_stockout": so_day, "stockout_date": so_date, "expiry_date": p.get("expiry_date")}
        if so_day is not None and so_day <= 30 and stock > 0:
            risks.append({**row, "risk": "critical" if so_day <= lead else "high" if so_day <= lead + 3 else "medium" if so_day <= 14 else "watch"})
        elif stock <= 0 and avg > 0:
            risks.append({**row, "risk": "critical"})
        need_now = (position <= reorder_point + 1e-9) and (avg > 0 or stock <= (p.get("min_stock") or 0))
        if need_now:
            qty = _round_qty(max(target - position, 0.0001), unit)
            if qty <= 0:
                sufficient += 1
                continue
            if stock <= 0:
                urgency = "critical"
            elif so_day is not None and so_day <= lead:
                urgency = "critical"
            elif so_day is not None and so_day <= lead + 3:
                urgency = "high"
            else:
                urgency = "medium"
            parts = [f"Stock {r4(stock):g} {unit} ≈ {cover_days if cover_days is not None else '–'} days of cover",
                     f"forecast demand {r4(d_lead):g} {unit} during the {lead}-day lead time + {r4(safety):g} safety"]
            if inc:
                parts.append(f"{r4(inc):g} already on order")
            if surplus_exp > 0:
                parts.append(f"{r4(surplus_exp):g} will expire before it can sell (excluded)")
            buy.append({**row, "urgency": urgency, "recommended_qty": qty, "est_cost": r2(qty * (p.get("cost_price") or 0)),
                        "reason": "; ".join(parts) + f". Buy to reach {r4(target):g} {unit}."})
        else:
            sufficient += 1
        if surplus_exp > 0 and not need_now:
            row["expiry_note"] = f"{r4(surplus_exp):g} {unit} unlikely to sell before {p['expiry_date']} — consider a discount; no purchase needed."
    order = {"critical": 0, "high": 1, "medium": 2}
    buy.sort(key=lambda r: (order[r["urgency"]], r["days_to_stockout"] if r["days_to_stockout"] is not None else 999))
    rorder = {"critical": 0, "high": 1, "medium": 2, "watch": 3}
    risks.sort(key=lambda r: (rorder[r["risk"]], r["days_to_stockout"] if r["days_to_stockout"] is not None else 0))
    return {"as_of": t.isoformat(),
            "forecast": ({"generated_at": fdoc["generated_at"], "model": fdoc["model"], "as_of": fdoc["as_of"]} if fdoc else None),
            "buy_today": buy, "stockout_risks": risks, "sufficient_count": sufficient,
            "est_total_cost": r2(sum(b["est_cost"] for b in buy)),
            "assumptions": {"service_level_z": Z, "review_days": REVIEW_DAYS,
                            "rule": "Buy when (usable stock + open orders) <= forecast demand over the lead time + safety stock. "
                                    "Quantity brings stock up to forecast demand over (lead time + 7 days) + safety stock."}}
