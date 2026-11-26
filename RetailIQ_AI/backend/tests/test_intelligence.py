import io, unittest
from datetime import timedelta, date
from tests.helpers import make_shop, add_product
from tests.fakemongo import FakeDB
from app import categories as cats
from app.seed_data import seed_demo
from app.services import (forecast_service as fs, recommendation_service as rec, festival_service as fest,
                          assistant_service as asst, ocr_service as ocr, billing_service as bs, purchase_service as pu,
                          inventory_service as inv, analytics_service as an, product_service as ps)
from app.services.utils import today, ServiceError

_SEEDED = {}
def seeded(cat="grocery", days=90):
    k = (cat, days)
    if k not in _SEEDED:
        db = FakeDB(); r = seed_demo(db, cat, days=days)
        biz = db["businesses"].find_one({"_id": r["business_id"]}); user = db["users"].find_one({"business_id": r["business_id"]})
        _SEEDED[k] = (db, biz, user, r)
    return _SEEDED[k]


class SeedConsistency(unittest.TestCase):
    def test_every_category_seeds_and_ledger_matches_stock(self):
        for cat in cats.CATEGORIES:
            db, biz, user, r = seeded(cat, 25)
            self.assertGreater(r["bills"], 20, cat)
            for p in db["products"].find({"business_id": biz["_id"]}):
                led = sum(m["qty_change"] for m in db["stock_movements"].find({"product_id": p["_id"]}))
                self.assertAlmostEqual(led, p["stock"], 3, f"{cat}/{p['name']}")
                self.assertGreaterEqual(p["stock"], 0)


class StatForecast(unittest.TestCase):
    def test_weekly_pattern_learned(self):
        last = today() - timedelta(days=1)
        vals = []
        for i in range(70):
            d = last - timedelta(days=69 - i)
            vals.append(20.0 if d.weekday() >= 5 else 10.0)
        rows = fs.stat_forecast(vals, last)
        self.assertEqual(len(rows), 30)
        for d, q, lo, hi in rows:
            self.assertAlmostEqual(q, 20 if d.weekday() >= 5 else 10, delta=2.5)
            self.assertLessEqual(lo, q); self.assertGreaterEqual(hi, q)

    def test_insufficient_history(self):
        self.assertIsNone(fs.stat_forecast([1.0] * 5, today())); self.assertIsNone(fs.stat_forecast([0.0] * 40, today()))

    def test_run_fallback_and_persist(self):
        db, biz, user, r = seeded("grocery", 90)
        doc = fs.run(db, biz, user, use_ai=False)
        self.assertEqual(doc["model"], "statistical-fallback"); self.assertGreater(len(doc["items"]), 20)
        it = doc["items"][0]
        self.assertEqual(len(it["daily"]), 30); self.assertTrue(all(x["qty"] >= 0 for x in it["daily"]))
        self.assertEqual(it["daily"][0]["date"], today().isoformat())
        pub = fs.public(doc, it["product_id"], db=db, business_id=biz["_id"])
        self.assertEqual(len(pub["selected"]["history"]), 60)

    def test_no_history_error(self):
        db, biz, user = make_shop()
        with self.assertRaises(ServiceError) as c: fs.run(db, biz, user, use_ai=False)
        self.assertEqual(c.exception.code, "no_history")


class BuyToday(unittest.TestCase):
    def build(self, stock, cat="Test", **kw):
        """A product with a steady 10/day, 60 days history, then set its stock."""
        db, biz, user = make_shop()
        p = add_product(db, biz, user, "Widget", unit="pcs", price=10, cost=5, stock=1000, min_stock=0, lead_time_days=3, **kw)
        for i in range(60, 0, -1):
            d = today() - timedelta(days=i)
            from datetime import datetime, time, timezone
            from app.services.utils import _tz
            when = datetime.combine(d, time(11, 0), tzinfo=_tz()).astimezone(timezone.utc)
            bs.create_bill(db, biz, user, {"items": [{"product_id": p["id"], "quantity": 10}]}, when=when)
        inv.adjust(db, biz, user, p["id"], new_stock=stock, reason="recount")
        return db, biz, user, p

    def test_plenty_of_stock_no_purchase(self):
        db, biz, user, p = self.build(500)
        r = rec.compute(db, biz, user)
        self.assertEqual(r["buy_today"], []); self.assertEqual(r["sufficient_count"], 1)

    def test_low_stock_recommends_with_sane_quantity(self):
        db, biz, user, p = self.build(25)
        r = rec.compute(db, biz, user)
        b = r["buy_today"][0]
        self.assertEqual(b["name"], "Widget"); self.assertIn(b["urgency"], ("critical", "high"))
        # cover = 3 lead + 7 review days at ~10/day => target ~100 + safety; buy ~ target - 25
        self.assertTrue(70 <= b["recommended_qty"] <= 100, b["recommended_qty"])
        self.assertEqual(b["stockout_date"], (today() + timedelta(days=2)).isoformat())  # 25 units / 10 per day -> runs out day 3
        self.assertIn(b["name"], [x["name"] for x in r["stockout_risks"]])

    def test_open_po_suppresses_purchase(self):
        db, biz, user, p = self.build(25)
        pu.create(db, biz, user, {"status": "ordered", "items": [{"product_id": p["id"], "quantity": 200, "unit_cost": 5}]})
        r = rec.compute(db, biz, user)
        self.assertEqual(r["buy_today"], [])

    def test_partial_po_reduces_quantity(self):
        db, biz, user, p = self.build(25)
        q0 = rec.compute(db, biz, user)["buy_today"][0]["recommended_qty"]
        pu.create(db, biz, user, {"status": "ordered", "items": [{"product_id": p["id"], "quantity": 4, "unit_cost": 5}]})
        q1 = rec.compute(db, biz, user)["buy_today"][0]["recommended_qty"]
        self.assertAlmostEqual(q0 - q1, 4, delta=1)

    def test_near_expiry_stock_not_counted(self):
        db, biz, user, p = self.build(100)    # 100 units ~ 10 days cover => fine normally
        self.assertEqual(rec.compute(db, biz, user)["buy_today"], [])
        db["products"].update_one({"_id": p["id"]}, {"$set": {"expiry_date": (today() + timedelta(days=2)).isoformat()}})
        r = rec.compute(db, biz, user)    # only ~20 can sell before expiry => 80 excluded
        b = r["buy_today"][0]
        self.assertAlmostEqual(b["near_expiry_surplus"], 80, delta=5); self.assertIn("expire", b["reason"])

    def test_out_of_stock_critical(self):
        db, biz, user, p = self.build(0)
        b = rec.compute(db, biz, user)["buy_today"][0]
        self.assertEqual(b["urgency"], "critical")

    def test_min_stock_rule_without_history(self):
        db, biz, user = make_shop()
        add_product(db, biz, user, "New", unit="pcs", stock=2, min_stock=10)
        b = rec.compute(db, biz, user)["buy_today"][0]
        self.assertEqual(b["basis"], "min_stock_rule")


class Festivals(unittest.TestCase):
    def test_upcoming_has_images_dates_and_honest_labels(self):
        db, biz, user, r = seeded("grocery", 90)
        u = fest.upcoming(db, biz, on=date(2026, 11, 13), horizon_days=90)
        names = [f["name"] for f in u["festivals"]]
        self.assertIn("Karthigai Deepam", names); self.assertIn("Christmas", names); self.assertIn("Pongal (Thai Pongal)", names)
        k = next(f for f in u["festivals"] if f["name"] == "Karthigai Deepam")
        self.assertEqual((k["date"], k["days_until"]), ("2026-11-24", 11)); self.assertTrue(k["image_url"].endswith(".svg"))
        self.assertTrue(k["products"])
        for p in k["products"]:
            self.assertIn(p["uplift_source"], ("assumption", "observed"))
        self.assertIn("ESTIMATE", u["disclaimer"])

    def test_other_category_gets_relevant_festivals_only(self):
        db, biz, user, r = seeded("clothing", 25)
        u = fest.upcoming(db, biz, on=date(2026, 11, 13), horizon_days=90)
        for f in u["festivals"]:
            for p in f["products"]:
                self.assertNotIn("rice", p["name"].lower())

    def test_weight_shape(self):
        o = {"date": "2026-12-25", "before": 8, "after": 1, "shape": "peak"}
        self.assertEqual(fest.weight(o, date(2026, 12, 25)), 1.0)
        self.assertEqual(fest.weight(o, date(2026, 12, 10)), 0.0)
        self.assertGreater(fest.weight(o, date(2026, 12, 24)), fest.weight(o, date(2026, 12, 20)))

    def test_observed_uplift_replaces_prior(self):
        db, biz, user = make_shop()
        p = add_product(db, biz, user, "Rice", unit="kg", stock=100000, min_stock=0)
        from datetime import datetime, time, timezone
        from app.services.utils import _tz
        fd = date(2026, 1, 15)  # Pongal 2026 (past) -> sell 3x around it
        for i in range(60, -6, -1):
            d = fd - timedelta(days=i)
            qty = 30 if abs((d - fd).days) <= 3 else 10
            when = datetime.combine(d, time(11), tzinfo=_tz()).astimezone(timezone.utc)
            bs.create_bill(db, biz, user, {"items": [{"product_id": p["id"], "quantity": qty}]}, when=when)
        u = fest.upcoming(db, biz, on=date(2026, 11, 13), horizon_days=90)
        pong = next(f for f in u["festivals"] if f["id"] == "pongal")
        row = pong["products"][0]
        self.assertEqual(row["uplift_source"], "observed"); self.assertEqual(row["observations"], 1)
        self.assertGreater(row["uplift_pct"], 40)

    def test_custom_festival(self):
        db, biz, user = make_shop()
        c = fest.custom_add(db, biz, user, {"name": "Shop Anniversary", "date": "2026-12-01", "keywords": "sweet, sugar", "uplift_pct": 50})
        self.assertTrue(any(o["name"] == "Shop Anniversary" for o in fest.occurrences(db, biz)))
        fest.custom_delete(db, biz, user, c["id"])
        with self.assertRaises(ServiceError): fest.custom_add(db, biz, user, {"name": "x", "date": "2026-12-01"})


class Assistant(unittest.TestCase):
    def test_answers_match_database(self):
        db, biz, user = make_shop()
        p = add_product(db, biz, user, "Rice", unit="kg", price=60, cost=50, stock=100, min_stock=10)
        add_product(db, biz, user, "Salt", unit="packet", price=20, cost=10, stock=2, min_stock=5)
        bs.create_bill(db, biz, user, {"items": [{"product_id": p["id"], "quantity": 10}]})
        a = asst.chat(db, biz, user, "What are my total sales today?")
        self.assertIn("600.00", a["answer"]); self.assertEqual(a["source"], "rules")
        self.assertIn("₹100.00", asst.chat(db, biz, user, "how much profit this month")["answer"])
        low = asst.chat(db, biz, user, "Which products are running out of stock?")["answer"]
        self.assertIn("Salt", low); self.assertNotIn("Rice –", low)
        inv_a = asst.chat(db, biz, user, "inventory value?")["answer"]
        self.assertIn("4,520.00", inv_a)   # 90kg*50 + 2*10
    def test_unknown_data_handled(self):
        db, biz, user = make_shop()
        a = asst.chat(db, biz, user, "Which products are expected to have higher demand next week?")["answer"]
        self.assertIn("forecast", a.lower())
        a2 = asst.chat(db, biz, user, "best selling products")["answer"]
        self.assertIn("No sales", a2)
        with self.assertRaises(ServiceError): asst.chat(db, biz, user, "  ")

    def test_seeded_questions(self):
        db, biz, user, r = seeded("grocery", 90)
        for q in ("Which products should I purchase today?", "Which products are expiring soon?", "best sellers",
                  "purchases this month", "demand next week", "upcoming festival", "tell me about Toor Dal"):
            ans = asst.chat(db, biz, user, q)
            self.assertTrue(ans["answer"] and ans["source"] == "rules", q)
        self.assertIn("Toor Dal", asst.chat(db, biz, user, "tell me about Toor Dal")["answer"])


class OCR(unittest.TestCase):
    def test_match_and_review_flow(self):
        db, biz, user = make_shop()
        add_product(db, biz, user, "Toor Dal", unit="kg"); add_product(db, biz, user, "Sugar", unit="kg"); add_product(db, biz, user, "Sunflower Oil 1L", unit="bottle")
        res = ocr.parse_text("Toor Dal 5 kg 120\n2 x Sugar 1kg 45\nSunflowr Oil 3 btl 130\nMystery Item 1 pcs")
        m = ocr.match_items(db, biz, res["items"])
        by = {x["name"]: x for x in m}
        self.assertEqual(by["Toor Dal"]["match_status"], "matched"); self.assertEqual(by["Sugar"]["quantity"], 2.0)
        self.assertIn(by["Sunflowr Oil"]["match_status"], ("matched", "review")); self.assertEqual(by["Mystery Item"]["match_status"], "unmatched")

    def test_scan_does_not_change_stock_and_links_on_confirm(self):
        db, biz, user = make_shop()
        p = add_product(db, biz, user, "Rice", unit="kg", stock=10)
        img = _render("Rice 2 kg 60\nSugar 1 kg 45")
        r = ocr.scan(db, biz, user, img, "note.png", "image/png", "sale")
        self.assertEqual(db["products"].find_one({"_id": p["id"]})["stock"], 10)
        self.assertTrue(r["needs_verification"]); self.assertEqual(r["provider"], "tesseract")
        self.assertTrue(any(i["name"].lower().startswith("rice") for i in r["items"]), r["items"])
        bs.create_bill(db, biz, user, {"items": [{"product_id": p["id"], "quantity": 2}], "scan_id": r["scan_id"]}, source="scan")
        self.assertEqual(db["scans"].find_one({"_id": r["scan_id"]})["status"], "confirmed")
        self.assertEqual(db["products"].find_one({"_id": p["id"]})["stock"], 8)

    def test_bad_files(self):
        db, biz, user = make_shop()
        with self.assertRaises(ServiceError): ocr.scan(db, biz, user, b"hello", "a.txt", "text/plain", "sale")
        with self.assertRaises(ServiceError): ocr.scan(db, biz, user, b"x", "a.png", "image/png", "bogus")


def _render(text):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (900, 400), "white"); d = ImageDraw.Draw(img)
    try: f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 42)
    except Exception: f = ImageFont.load_default()
    d.multiline_text((30, 30), text, fill="black", font=f, spacing=20)
    b = io.BytesIO(); img.save(b, "PNG"); return b.getvalue()


if __name__ == "__main__":
    unittest.main()
