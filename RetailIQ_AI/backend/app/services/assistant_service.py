"""AI assistant grounded in the shop's live database.

1. build_context(): runs real queries (sales, purchases, inventory, BUY TODAY, forecast, festivals,
   product lookups) and returns compact JSON — the ONLY facts the model may use.
2. Gemini answers strictly from that JSON (server-side key; never exposed to the browser).
3. Without a key (or if Gemini fails) a deterministic rule-based answerer reads the SAME JSON, so
   answers are still real numbers — never invented."""
from __future__ import annotations
import json
import re
from datetime import timedelta
from app import config
from app.services import analytics_service as an, festival_service, forecast_service, inventory_service, recommendation_service
from app.services.ocr_service import similarity
from app.services.utils import today, r2, r4, parse_date

SYSTEM = """You are the AI assistant inside a retail business-management app for the shop named in STORE_DATA.
Rules:
- Answer ONLY from the JSON in STORE_DATA. Never invent or estimate sales, stock, purchases, profit, prices or dates.
- If the data needed is missing or empty, say clearly that it is not available (and what the user could do, e.g. record bills or generate forecasts).
- Quote numbers exactly; currency is Indian Rupees (use the ₹ symbol). Mention the time period you used.
- Forecast numbers are ESTIMATES (say "forecast" / "expected"); sales and stock are ACTUAL records.
- Be concise and practical for a shop owner. Use short lists for several items. Reply in the user's language (English or Tamil).
- You cannot change data. If asked to perform an action (create a bill, order stock), explain which screen to use."""


def _slim(rows, keys, n=15):
    return [{k: r.get(k) for k in keys} for r in rows[:n]]


def build_context(db, business, question: str) -> dict:
    bid, t = business["_id"], today()
    ctx: dict = {"store": {"name": business["name"], "category": business["category"], "today": t.isoformat(),
                           "weekday": t.strftime("%A")}}
    mk = lambda s, e: dict(zip(("sales_incl_tax", "net_sales", "cogs", "bills"), an.sales_between(db, bid, s, e)))
    def pack(s, e):
        d = mk(s, e); d["gross_profit"] = r2(d["net_sales"] - d["cogs"]); d["period"] = f"{s.isoformat()} to {e.isoformat()}"
        d["purchases_received"] = r2(sum(p["total"] for p in an._purchases(db, bid, s, e)))
        return d
    ws = t - timedelta(days=t.weekday()); ms = t.replace(day=1)
    lm_end = ms - timedelta(days=1); lm_start = lm_end.replace(day=1)
    ctx["periods"] = {"today": pack(t, t), "yesterday": pack(t - timedelta(days=1), t - timedelta(days=1)),
                      "this_week": pack(ws, t), "last_7_days": pack(t - timedelta(days=6), t),
                      "this_month": pack(ms, t), "last_month": pack(lm_start, lm_end),
                      "last_30_days": pack(t - timedelta(days=29), t)}
    ov = an.overview(db, business, (t - timedelta(days=29)).isoformat(), t.isoformat(), "day")
    ctx["top_sellers_last_30_days"] = _slim(ov["top_products"], ("name", "units", "unit", "revenue", "profit"), 10)
    ctx["slow_movers_last_30_days"] = _slim(ov["slow_movers"], ("name", "stock", "unit", "units_sold", "last_sold", "stock_value"), 8)
    ctx["category_sales_last_30_days"] = ov["category_sales"][:8]
    ctx["supplier_purchases_last_30_days"] = ov["supplier_purchases"][:8]
    ctx["daily_sales_last_14_days"] = [{"date": x["period"], "sales": x["sales"], "bills": x["bills"]} for x in ov["series"][-14:]]
    inv = inventory_service.summary(db, business)
    ctx["inventory"] = {k: inv[k] for k in ("total_products", "total_units", "cost_value", "retail_value", "potential_margin",
                                            "low_stock_count", "out_of_stock_count", "expiring_count", "expired_count", "expiry_risk_value")}
    keys = ("name", "stock", "min_stock", "unit", "expiry_date", "days_to_expiry", "supplier_name", "shelf_name")
    ctx["low_stock_products"] = _slim(inv["low_stock"], keys)
    ctx["out_of_stock_products"] = _slim(inv["out_of_stock"], keys)
    ctx["expiring_soon_products"] = _slim(inv["expiring_soon"], keys)
    ctx["expired_products_in_stock"] = _slim(inv["expired"], keys)
    ctx["inventory_by_category"] = inv["by_category"][:8]
    rec = recommendation_service.compute(db, business)
    ctx["forecast_info"] = rec["forecast"] or "No forecast generated yet (no sales history)."
    ctx["buy_today"] = _slim(rec["buy_today"], ("name", "urgency", "recommended_qty", "unit", "stock", "incoming", "days_to_stockout",
                                                "stockout_date", "est_cost", "supplier_name", "reason", "basis"), 15)
    ctx["stockout_risks_next_30_days"] = _slim(rec["stockout_risks"], ("name", "risk", "stock", "unit", "days_to_stockout", "stockout_date"), 10)
    ctx["buy_today_total_estimated_cost"] = rec["est_total_cost"]
    f = forecast_service.latest(db, bid)
    if f:
        rows = []
        for it in f["items"]:
            nxt7 = sum(x["qty"] for x in it["daily"][:7])
            prev7 = it["recent_avg_daily"] * 7
            rows.append({"name": it["name"], "unit": it["unit"], "forecast_next_7_days": r4(nxt7), "actual_avg_last_28d_per_7_days": r4(prev7),
                         "expected_change_pct": round((nxt7 / prev7 - 1) * 100) if prev7 > 0 else None,
                         "forecast_next_30_days": it["total_30d"]})
        rows.sort(key=lambda r: -(r["expected_change_pct"] if r["expected_change_pct"] is not None else -999))
        ctx["forecast_higher_demand_next_week"] = [r for r in rows if (r["expected_change_pct"] or 0) > 0][:10]
        ctx["forecast_top_products_next_30_days"] = sorted(rows, key=lambda r: -r["forecast_next_30_days"])[:10]
    fest = festival_service.upcoming(db, business, horizon_days=60)
    ctx["upcoming_festivals"] = [{"name": x["name"], "date": x["date"], "days_until": x["days_until"], "date_is_approximate": bool(x["date_note"]),
                                  "products_affected": [{"name": p["name"], "uplift_pct": p["uplift_pct"], "source": p["uplift_source"],
                                                         "suggested_extra_units": p["suggested_extra_units"], "unit": p["unit"]} for p in x["products"][:6]]}
                                 for x in fest["festivals"][:5]]
    # product-specific lookups (names mentioned in the question)
    q = question.lower()
    found = []
    for p in db["products"].find({"business_id": bid, "active": {"$ne": False}}):
        nm = p["name"].lower()
        if nm in q or any(w in q for w in nm.split() if len(w) > 3) or similarity(q, nm) > 0.8:
            found.append(p)
    if found:
        series = an.overview  # noqa
        lookups = []
        for p in found[:6]:
            sold = sum(l["quantity"] for s in db["sales"].find({"business_id": bid, "status": "completed", "date": {"$gte": (t - timedelta(days=29)).isoformat()},
                                                               "items.product_id": p["_id"]}) for l in s["items"] if l["product_id"] == p["_id"])
            lookups.append({"name": p["name"], "sku": p["sku"], "category": p.get("category"), "stock": p["stock"], "unit": p["unit"],
                            "min_stock": p.get("min_stock"), "selling_price": p["selling_price"], "cost_price": p.get("cost_price"),
                            "expiry_date": p.get("expiry_date"), "supplier": p.get("supplier_name"), "shelf": p.get("shelf_name"),
                            "units_sold_last_30_days": r4(sold), "attributes": p.get("attributes")})
        ctx["products_mentioned"] = lookups
    return ctx


# ------------------------------ rule-based answerer ---------------------------------
INR = lambda x: "₹{:,.2f}".format(x or 0)
def _fmt(x): return f"{x:g}"


def rule_answer(question: str, ctx: dict) -> tuple[str, list[str]]:
    q = question.lower()
    P = ctx["periods"]
    has = lambda *w: any(x in q for x in w)
    used = []
    def period():
        for k, words in (("yesterday", ("yesterday", "நேற்று")), ("last_month", ("last month",)), ("this_month", ("this month", "month", "மாத")),
                         ("this_week", ("this week", "week")), ("last_30_days", ("30 days",)), ("today", ("today", "இன்று"))):
            if has(*words):
                return k
        return "today"
    out = []
    if has("profit", "லாபம்", "loss"):
        k = "this_month" if not has("today", "yesterday", "week", "last month") else period(); p = P[k]; used.append(f"periods.{k}")
        out.append(f"Gross profit for {k.replace('_',' ')} ({p['period']}): {INR(p['gross_profit'])} on net sales of {INR(p['net_sales'])} across {p['bills']} bills. (Net sales minus cost of goods sold.)")
    elif has("purchase", "bought", "supplier") and has("total", "how much", "month", "spent", "week", "today", "yesterday") and not has("buy today", "should i", "what to"):
        k = period() if has("today", "yesterday", "week", "last month", "30") else "this_month"; p = P[k]; used.append(f"periods.{k}")
        out.append(f"Purchases received {k.replace('_',' ')} ({p['period']}): {INR(p['purchases_received'])}.")
    elif has("sales", "sold", "revenue", "விற்பனை", "earn", "turnover") and not has("best", "top", "category", "slow"):
        k = period(); p = P[k]; used.append(f"periods.{k}")
        out.append(f"Sales {k.replace('_',' ')} ({p['period']}): {INR(p['sales_incl_tax'])} (incl. tax) from {p['bills']} bills; net sales {INR(p['net_sales'])}.")
    if has("best", "top sell", "top-sell", "most sold", "popular"):
        used.append("top_sellers_last_30_days"); t = ctx["top_sellers_last_30_days"]
        out.append("Best sellers (last 30 days, by units): " + "; ".join(f"{x['name']} – {_fmt(x['units'])} {x['unit']} ({INR(x['revenue'])})" for x in t[:7]) if t else "No sales recorded in the last 30 days, so best sellers are not available yet.")
    if has("slow", "not selling", "dead stock"):
        used.append("slow_movers_last_30_days"); t = ctx["slow_movers_last_30_days"]
        out.append("Slowest movers (in stock, least sold in 30 days): " + "; ".join(f"{x['name']} – sold {_fmt(x['units_sold'])}, stock {_fmt(x['stock'])} {x['unit']}" for x in t[:6]) if t else "No slow-moving data available.")
    if has("out of stock", "run out", "running out", "low stock", "low-stock", "ஸ்டாக்", "shortage", "stockout", "finish"):
        used += ["low_stock_products", "out_of_stock_products", "stockout_risks_next_30_days"]
        o, l, r = ctx["out_of_stock_products"], ctx["low_stock_products"], ctx["stockout_risks_next_30_days"]
        if o: out.append("Out of stock: " + ", ".join(x["name"] for x in o[:10]) + ".")
        if l: out.append("Low stock (at/below minimum): " + "; ".join(f"{x['name']} {_fmt(x['stock'])}/{_fmt(x['min_stock'])} {x['unit']}" for x in l[:10]) + ".")
        if r: out.append("Forecast to run out soon: " + "; ".join(f"{x['name']} (~{x['days_to_stockout']} days, {x['stockout_date']})" for x in r[:6] if x['days_to_stockout']) + ".")
        if not (o or l or r): out.append("Nothing is out of stock, at its minimum level, or forecast to run out in the next 30 days.")
    if has("buy", "purchase today", "reorder", "order today", "restock", "should i purchase", "what to purchase"):
        used.append("buy_today"); b = ctx["buy_today"]
        out.append(("BUY TODAY: " + "; ".join(f"{x['name']} – {_fmt(x['recommended_qty'])} {x['unit']} ({x['urgency']})" for x in b[:10]) +
                    f". Estimated cost {INR(ctx['buy_today_total_estimated_cost'])}.") if b else "No products need to be bought today — stock plus open orders covers forecast demand.")
    if has("inventory value", "stock value", "worth", "valuation", "inventory"):
        used.append("inventory"); i = ctx["inventory"]
        out.append(f"Inventory: {i['total_products']} products, {_fmt(i['total_units'])} units; value at cost {INR(i['cost_value'])}, at selling price {INR(i['retail_value'])}.")
    if has("expir", "expiry", "expire", "spoil"):
        used += ["expiring_soon_products", "expired_products_in_stock"]
        e, x = ctx["expiring_soon_products"], ctx["expired_products_in_stock"]
        if x: out.append("ALREADY EXPIRED (still in stock): " + "; ".join(f"{i['name']} ({i['expiry_date']})" for i in x[:8]) + ".")
        out.append(("Expiring soon: " + "; ".join(f"{i['name']} – {i['expiry_date']} ({i['days_to_expiry']} days, {_fmt(i['stock'])} {i['unit']})" for i in e[:8]) + ".") if e else "No products are near expiry.")
    if has("next week", "higher demand", "demand", "forecast", "expected"):
        used.append("forecast_higher_demand_next_week"); h = ctx.get("forecast_higher_demand_next_week")
        if h: out.append("Expected higher demand next week (forecast vs recent average): " + "; ".join(f"{x['name']} +{x['expected_change_pct']}% ({_fmt(x['forecast_next_7_days'])} {x['unit']})" for x in h[:7]) + ". These are forecasts, not actual sales.")
        else: out.append("No forecast is available yet (needs sales history — open the DNN Forecasts page and generate one)." if "forecast_info" in ctx and isinstance(ctx["forecast_info"], str) else "No products are forecast to rise next week versus their recent average.")
    if has("festival", "pongal", "diwali", "deepavali", "christmas", "holiday", "season"):
        used.append("upcoming_festivals"); f = ctx["upcoming_festivals"]
        out.append(("Upcoming: " + "; ".join(f"{x['name']} on {x['date']} ({x['days_until']} days)" + (" – products: " + ", ".join(p['name'] for p in x['products_affected'][:4]) if x['products_affected'] else "") for x in f[:4]) + ". Uplift numbers are estimates.") if f else "No festival signals in the next 60 days.")
    if ctx.get("products_mentioned") and not out:
        used.append("products_mentioned")
        for p in ctx["products_mentioned"][:4]:
            out.append(f"{p['name']}: stock {_fmt(p['stock'])} {p['unit']}, price {INR(p['selling_price'])}, sold {_fmt(p['units_sold_last_30_days'])} in the last 30 days" + (f", expires {p['expiry_date']}" if p.get("expiry_date") else "") + ".")
    if not out:
        t = P["today"]; m = P["this_month"]; i = ctx["inventory"]
        out.append(f"Here is your snapshot — Today: {INR(t['sales_incl_tax'])} from {t['bills']} bills. This month: {INR(m['sales_incl_tax'])}, gross profit {INR(m['gross_profit'])}. "
                   f"Inventory value {INR(i['cost_value'])}; {i['low_stock_count']} low and {i['out_of_stock_count']} out of stock; {len(ctx['buy_today'])} products to buy today. "
                   "Ask me about sales, profit, purchases, low stock, best sellers, BUY TODAY, expiring items, next week's demand or festivals.")
        used.append("snapshot")
    return "\n\n".join(out), used


def chat(db, business, user, message: str, history: list[dict] | None = None) -> dict:
    message = (message or "").strip()
    if not message:
        from app.services.utils import ServiceError
        raise ServiceError(422, "Type a question first.")
    ctx = build_context(db, business, message)
    if config.GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=config.GEMINI_API_KEY)
            convo = []
            for h in (history or [])[-6:]:
                role = "user" if h.get("role") == "user" else "model"
                convo.append(types.Content(role=role, parts=[types.Part(text=str(h.get("content", ""))[:1500])]))
            convo.append(types.Content(role="user", parts=[types.Part(
                text=f"STORE_DATA (JSON):\n{json.dumps(ctx, ensure_ascii=False, default=str)}\n\nQUESTION: {message}")]))
            resp = client.models.generate_content(model=config.GEMINI_MODEL, contents=convo,
                                                  config=types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.2))
            ans = (resp.text or "").strip()
            if ans:
                return {"answer": ans, "source": f"gemini:{config.GEMINI_MODEL}", "data_used": [k for k in ctx.keys()]}
        except Exception as e:
            ans, used = rule_answer(message, ctx)
            return {"answer": ans, "source": "rules", "data_used": used,
                    "note": f"Gemini unavailable ({type(e).__name__}); answered from your data with built-in rules."}
    ans, used = rule_answer(message, ctx)
    return {"answer": ans, "source": "rules", "data_used": used,
            "note": "GEMINI_API_KEY is not set — answered from your live data with built-in rules."}
