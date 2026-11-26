"""All analytics are computed from real sales / purchases / ledger documents — no constants."""
from __future__ import annotations
from collections import defaultdict
from datetime import date, timedelta
from app.services import inventory_service
from app.services.utils import ServiceError, today, parse_date, r2, r4, date_range


def _range(date_from, date_to, default_days=30):
    end = parse_date(date_to) or today()
    start = parse_date(date_from) or end - timedelta(days=default_days - 1)
    if start > end:
        raise ServiceError(422, "'From' date must be on or before 'To' date.")
    if (end - start).days > 1100:
        raise ServiceError(422, "Date range too large (max ~3 years).")
    return start, end


def _bucket(d: date, gran: str) -> str:
    if gran == "day":
        return d.isoformat()
    if gran == "week":
        return (d - timedelta(days=d.weekday())).isoformat()  # Monday
    return d.strftime("%Y-%m")


def _sales(db, bid, start, end, completed_only=True):
    q = {"business_id": bid, "date": {"$gte": start.isoformat(), "$lte": end.isoformat()}}
    if completed_only:
        q["status"] = "completed"
    return list(db["sales"].find(q))


def _purchases(db, bid, start, end):
    return list(db["purchases"].find({"business_id": bid, "status": "received",
                                      "date": {"$gte": start.isoformat(), "$lte": end.isoformat()}}))


def sale_figures(s):
    net = s["subtotal"] - s.get("discount", 0)
    cogs = sum(l["quantity"] * (l.get("cost_price") or 0) for l in s["items"])
    return net, cogs


def sales_between(db, bid, start, end):
    """(sales_total_incl_tax, net_sales, cogs, bills) for a window."""
    rows = _sales(db, bid, start, end)
    net = cogs = 0.0
    for s in rows:
        n, c = sale_figures(s)
        net += n
        cogs += c
    return r2(sum(s["total"] for s in rows)), r2(net), r2(cogs), len(rows)


def overview(db, business, date_from=None, date_to=None, granularity=None):
    bid = business["_id"]
    start, end = _range(date_from, date_to)
    days = (end - start).days + 1
    gran = granularity if granularity in ("day", "week", "month") else ("day" if days <= 45 else "week" if days <= 200 else "month")
    sales, purchases = _sales(db, bid, start, end), _purchases(db, bid, start, end)

    ts: dict = defaultdict(lambda: {"sales": 0.0, "net_sales": 0.0, "purchases": 0.0, "cogs": 0.0, "bills": 0})
    keys = {_bucket(d, gran) for d in date_range(start, end)}
    for k in keys:
        ts[k]
    prod: dict = {}
    cat: dict = defaultdict(lambda: {"revenue": 0.0, "units": 0.0, "profit": 0.0})
    pay: dict = defaultdict(lambda: {"amount": 0.0, "bills": 0})
    tot_total = tot_net = tot_cogs = tot_tax = tot_disc = 0.0
    last_sold: dict = {}
    for s in sales:
        d = date.fromisoformat(s["date"])
        b = ts[_bucket(d, gran)]
        net, cogs = sale_figures(s)
        b["sales"] += s["total"]; b["net_sales"] += net; b["cogs"] += cogs; b["bills"] += 1
        tot_total += s["total"]; tot_net += net; tot_cogs += cogs; tot_tax += s.get("tax", 0); tot_disc += s.get("discount", 0)
        pay[s["payment_method"]]["amount"] += s["total"]; pay[s["payment_method"]]["bills"] += 1
        share = (net / s["subtotal"]) if s["subtotal"] else 1
        for l in s["items"]:
            rev = l["line_total"] * share
            e = prod.setdefault(l["product_id"], {"product_id": l["product_id"], "name": l["name"], "unit": l["unit"],
                                                  "units": 0.0, "revenue": 0.0, "profit": 0.0, "bills": 0})
            e["units"] += l["quantity"]; e["revenue"] += rev
            e["profit"] += rev - l["quantity"] * (l.get("cost_price") or 0); e["bills"] += 1
            last_sold[l["product_id"]] = max(last_sold.get(l["product_id"], ""), s["date"])
    p_by_id = {p["_id"]: p for p in db["products"].find({"business_id": bid})}
    for pid, e in prod.items():
        c = (p_by_id.get(pid) or {}).get("category") or "Uncategorised"
        cat[c]["revenue"] += e["revenue"]; cat[c]["units"] += e["units"]; cat[c]["profit"] += e["profit"]

    sup: dict = defaultdict(lambda: {"amount": 0.0, "orders": 0})
    tot_pur = 0.0
    for pu in purchases:
        ts[_bucket(date.fromisoformat(pu["date"]), gran)]["purchases"] += pu["total"]
        sup[pu.get("supplier_name") or "Unspecified"]["amount"] += pu["total"]
        sup[pu.get("supplier_name") or "Unspecified"]["orders"] += 1
        tot_pur += pu["total"]

    series = []
    for k in sorted(ts):
        v = ts[k]
        series.append({"period": k, "sales": r2(v["sales"]), "net_sales": r2(v["net_sales"]), "purchases": r2(v["purchases"]),
                       "profit": r2(v["net_sales"] - v["cogs"]), "bills": v["bills"]})

    products = sorted(prod.values(), key=lambda e: -e["units"])
    by_rev = sorted(prod.values(), key=lambda e: -e["revenue"])
    fmt = lambda e: {**e, "units": r4(e["units"]), "revenue": r2(e["revenue"]), "profit": r2(e["profit"])}
    # slow movers: in stock, but sold least in the window (including zero sales)
    slow = []
    for pid, p in p_by_id.items():
        if p.get("active") is False or (p.get("stock") or 0) <= 0:
            continue
        sold = prod.get(pid, {}).get("units", 0.0)
        slow.append({"product_id": pid, "name": p["name"], "unit": p["unit"], "stock": p["stock"], "units_sold": r4(sold),
                     "last_sold": last_sold.get(pid), "stock_value": r2(p["stock"] * (p.get("cost_price") or 0)),
                     "days_of_stock": (round(p["stock"] / (sold / days), 1) if sold > 0 else None)})
    slow.sort(key=lambda x: (x["units_sold"], -x["stock_value"]))

    mv: dict = defaultdict(lambda: {"sold": 0.0, "purchased": 0.0, "adjusted": 0.0})
    for m in db["stock_movements"].find({"business_id": bid, "date": {"$gte": start.isoformat(), "$lte": end.isoformat()}}):
        b = mv[_bucket(date.fromisoformat(m["date"]), gran)]
        if m["type"] in ("SALE",):
            b["sold"] += -m["qty_change"]
        elif m["type"] in ("PURCHASE", "OPENING"):
            b["purchased"] += m["qty_change"]
        elif m["type"] == "VOID":
            b["sold"] -= m["qty_change"]
        else:
            b["adjusted"] += m["qty_change"]
    movement_trend = [{"period": k, **{a: r4(b) for a, b in v.items()}} for k, v in sorted(mv.items())]

    inv = inventory_service.summary(db, business)
    gross = r2(tot_net - tot_cogs)
    return {
        "range": {"from": start.isoformat(), "to": end.isoformat(), "days": days, "granularity": gran},
        "totals": {"sales_total": r2(tot_total), "net_sales": r2(tot_net), "tax_collected": r2(tot_tax),
                   "discounts": r2(tot_disc), "cogs": r2(tot_cogs), "gross_profit": gross,
                   "margin_pct": r2(gross / tot_net * 100) if tot_net else 0.0, "purchases": r2(tot_pur),
                   "bills": len(sales), "avg_bill": r2(tot_total / len(sales)) if sales else 0.0,
                   "units_sold": r4(sum(e["units"] for e in prod.values())),
                   "profit_basis": "gross profit = net sales (after discount, before tax) minus cost of goods sold at the cost price recorded on each bill"},
        "series": series,
        "top_products": [fmt(e) for e in products[:10]],
        "top_by_revenue": [fmt(e) for e in by_rev[:10]],
        "slow_movers": slow[:10],
        "category_sales": sorted([{"category": k, "revenue": r2(v["revenue"]), "units": r4(v["units"]), "profit": r2(v["profit"])}
                                  for k, v in cat.items()], key=lambda x: -x["revenue"]),
        "supplier_purchases": sorted([{"supplier": k, "amount": r2(v["amount"]), "orders": v["orders"]} for k, v in sup.items()],
                                     key=lambda x: -x["amount"]),
        "payment_methods": [{"method": k, "amount": r2(v["amount"]), "bills": v["bills"]} for k, v in pay.items()],
        "movement_trend": movement_trend,
        "inventory": {"cost_value": inv["cost_value"], "retail_value": inv["retail_value"], "units": inv["total_units"],
                      "by_category": inv["by_category"]},
    }


def dashboard(db, business):
    bid = business["_id"]
    t = today()
    st, sn, sc, sb = sales_between(db, bid, t, t)
    yt, yn, yc, yb = sales_between(db, bid, t - timedelta(days=1), t - timedelta(days=1))
    ws = t - timedelta(days=t.weekday())
    wt, wn, wc, wb = sales_between(db, bid, ws, t)
    ms = t.replace(day=1)
    mt, mn, mc, mb = sales_between(db, bid, ms, t)
    pur_month = r2(sum(p["total"] for p in _purchases(db, bid, ms, t)))
    inv = inventory_service.summary(db, business)
    last7 = overview(db, business, (t - timedelta(days=13)).isoformat(), t.isoformat(), "day")
    recent = list(db["sales"].find({"business_id": bid}).sort("created_at", -1))[:6]
    return {
        "today": {"sales": st, "net_sales": sn, "profit": r2(sn - sc), "bills": sb},
        "yesterday": {"sales": yt, "bills": yb},
        "week": {"sales": wt, "profit": r2(wn - wc), "bills": wb},
        "month": {"sales": mt, "net_sales": mn, "profit": r2(mn - mc), "purchases": pur_month, "bills": mb},
        "inventory": {k: inv[k] for k in ("total_products", "total_units", "cost_value", "retail_value", "low_stock_count",
                                          "out_of_stock_count", "expiring_count", "expired_count", "expiry_risk_value")},
        "low_stock": inv["low_stock"][:6] + inv["out_of_stock"][:4],
        "expiring_soon": inv["expiring_soon"][:6],
        "trend": last7["series"], "top_products": last7["top_products"][:5],
        "open_purchase_orders": db["purchases"].count_documents({"business_id": bid, "status": "ordered"}),
        "recent_bills": [{"id": s["_id"], "bill_no": s["bill_no"], "total": s["total"], "created_at": s["created_at"],
                          "payment_method": s["payment_method"], "status": s["status"], "customer_name": s.get("customer_name")} for s in recent],
    }
