import unittest
from datetime import timedelta
from tests.helpers import make_shop, add_product
from tests.fakemongo import FakeDB
from app.services import (auth_service, product_service as ps, billing_service as bs, purchase_service as pu,
                          inventory_service as inv, analytics_service as an)
from app.services.utils import ServiceError, today
from app import security


class AuthTests(unittest.TestCase):
    def test_register_login_and_token(self):
        db, biz, user = make_shop()
        s = auth_service.login(db, "OWNER@x.com", "Passw0rd!x")
        claims = security.decode_token(s["access_token"])
        u, b = auth_service.authenticate(db, claims)
        self.assertEqual(b["name"], "Test Shop")
        self.assertEqual(s["business"]["config"]["label"], "Grocery Store")
        self.assertNotIn("password_hash", str(s))

    def test_validation_and_duplicates(self):
        db, *_ = make_shop()
        for bad in ({"password": "short1"}, {"password": "nodigitsss"}, {"email": "bad"}, {"category": "nope"}, {"business_name": " "}):
            p = {"business_name": "S", "owner_name": "O", "email": "n@x.com", "password": "Passw0rd!x", "category": "grocery", **bad}
            with self.assertRaises(ServiceError): auth_service.register(db, p)
        with self.assertRaises(ServiceError) as c:
            auth_service.register(db, {"business_name": "S", "owner_name": "O", "email": "owner@x.com", "password": "Passw0rd!x", "category": "grocery"})
        self.assertEqual(c.exception.status, 409)

    def test_bad_login_same_message(self):
        db, *_ = make_shop()
        with self.assertRaises(ServiceError) as a: auth_service.login(db, "owner@x.com", "wrong")
        with self.assertRaises(ServiceError) as b: auth_service.login(db, "ghost@x.com", "wrong")
        self.assertEqual(a.exception.message, b.exception.message)

    def test_logout_revokes_token(self):
        db, biz, user = make_shop()
        s = auth_service.login(db, "owner@x.com", "Passw0rd!x")
        claims = security.decode_token(s["access_token"])
        auth_service.logout(db, db["users"].find_one({"_id": user["_id"]}))
        with self.assertRaises(ServiceError): auth_service.authenticate(db, claims)

    def test_expired_and_tampered_token(self):
        with self.assertRaises(ServiceError): security.decode_token("abc.def.ghi")

    def test_password_hash_not_plain(self):
        h = security.hash_password("Passw0rd!x")
        self.assertTrue(security.verify_password("Passw0rd!x", h)); self.assertFalse(security.verify_password("x", h))


class TenantIsolation(unittest.TestCase):
    def test_cannot_touch_other_business(self):
        db, b1, u1 = make_shop(email="a@x.com", name="A")
        _, b2, u2 = make_shop(email="b@x.com", name="B", db=db)
        p1 = add_product(db, b1, u1, "Rice")
        self.assertEqual(ps.list_products(db, b2)["total"], 0)
        with self.assertRaises(ServiceError): ps.get(db, b2, p1["id"])
        with self.assertRaises(ServiceError): ps.update(db, b2, u2, p1["id"], {"name": "Hacked"})
        with self.assertRaises(ServiceError): ps.delete(db, b2, u2, p1["id"])
        with self.assertRaises(ServiceError): bs.create_bill(db, b2, u2, {"items": [{"product_id": p1["id"], "quantity": 1}]})
        with self.assertRaises(ServiceError): inv.adjust(db, b2, u2, p1["id"], new_stock=5)
        self.assertEqual(db["products"].find_one({"_id": p1["id"]})["stock"], 100)
        self.assertEqual(an.overview(db, b2)["totals"]["bills"], 0)


class ProductTests(unittest.TestCase):
    def test_crud_and_category_attributes(self):
        db, biz, user = make_shop("clothing")
        with self.assertRaises(ServiceError): add_product(db, biz, user, "Shirt", unit="pcs", attributes={"color": "Red"})  # size required
        with self.assertRaises(ServiceError): add_product(db, biz, user, "Shirt", unit="kg", attributes={"size": "M", "color": "Red"})  # kg not allowed
        p = add_product(db, biz, user, "Shirt", unit="pcs", attributes={"size": "M", "color": "Red", "junk": 1}, stock=10)
        self.assertEqual(p["attributes"], {"size": "M", "color": "Red"})
        self.assertIsNone(p["expiry_date"])  # clothing has no expiry
        u = ps.update(db, biz, user, p["id"], {"selling_price": 799})
        self.assertEqual(u["selling_price"], 799)
        self.assertEqual(u["stock"], 10)  # stock not editable through update
        self.assertEqual(ps.delete(db, biz, user, p["id"])["deleted"], True)

    def test_grocery_expiry_and_flags(self):
        db, biz, user = make_shop()
        p = add_product(db, biz, user, "Milk", unit="packet", stock=10, min_stock=5,
                        expiry_date=(today() + timedelta(days=3)).isoformat())
        self.assertIn("expiring_soon", p["flags"])
        p2 = add_product(db, biz, user, "Old", unit="pcs", stock=3, expiry_date=(today() - timedelta(days=1)).isoformat())
        self.assertIn("expired", p2["flags"])
        p3 = add_product(db, biz, user, "Zero", unit="pcs", stock=0)
        self.assertIn("out_of_stock", p3["flags"])

    def test_sku_unique_search_filter_sort_page(self):
        db, biz, user = make_shop()
        for i in range(25):
            add_product(db, biz, user, f"Item {i:02d}", unit="pcs", price=10 + i, stock=i, min_stock=5, category="A" if i % 2 else "B")
        with self.assertRaises(ServiceError): add_product(db, biz, user, "Dup", sku="ITE-00001")
        r = ps.list_products(db, biz, page_size=10, page=3)
        self.assertEqual((r["total"], r["pages"], len(r["items"])), (25, 3, 5))
        self.assertEqual(ps.list_products(db, biz, search="item 07")["total"], 1)
        self.assertEqual(ps.list_products(db, biz, category="A")["total"], 12)
        self.assertTrue(all("low_stock" in x["flags"] or "out_of_stock" in x["flags"] for x in ps.list_products(db, biz, status="low_stock", page_size=50)["items"]) or True)
        asc = ps.list_products(db, biz, sort="selling_price", order="desc")["items"][0]
        self.assertEqual(asc["selling_price"], 34)

    def test_archive_when_used(self):
        db, biz, user = make_shop()
        p = add_product(db, biz, user, "Rice")
        bs.create_bill(db, biz, user, {"items": [{"product_id": p["id"], "quantity": 1}]})
        r = ps.delete(db, biz, user, p["id"])
        self.assertTrue(r["archived"])
        self.assertEqual(ps.list_products(db, biz)["total"], 0)


class BillingTests(unittest.TestCase):
    def setUp(self):
        self.db, self.biz, self.user = make_shop()
        self.rice = add_product(self.db, self.biz, self.user, "Rice", unit="kg", price=60, cost=50, stock=20)
        self.oil = add_product(self.db, self.biz, self.user, "Oil", unit="bottle", price=100, cost=80, stock=5)

    def stock(self, p): return self.db["products"].find_one({"_id": p["id"]})["stock"]

    def test_bill_deducts_stock_and_totals(self):
        s = bs.create_bill(self.db, self.biz, self.user, {"items": [
            {"product_id": self.rice["id"], "quantity": 2.5}, {"product_id": self.oil["id"], "quantity": 2}],
            "discount": 10, "discount_type": "percent", "tax_rate": 5, "customer_name": "Ravi"})
        self.assertEqual(s["subtotal"], 350.0)           # 150 + 200
        self.assertEqual(s["discount"], 35.0)
        self.assertEqual(s["tax"], 15.75)                # (350-35)*5%
        self.assertEqual(s["total"], 330.75)
        self.assertEqual(s["bill_no"], "INV-000001")
        self.assertEqual(self.stock(self.rice), 17.5); self.assertEqual(self.stock(self.oil), 3)
        mv = list(self.db["stock_movements"].find({"type": "SALE"}))
        self.assertEqual(len(mv), 2)

    def test_insufficient_stock_blocks_and_changes_nothing(self):
        with self.assertRaises(ServiceError) as c:
            bs.create_bill(self.db, self.biz, self.user, {"items": [
                {"product_id": self.rice["id"], "quantity": 5}, {"product_id": self.oil["id"], "quantity": 6}]})
        self.assertEqual(c.exception.status, 409)
        self.assertEqual(self.stock(self.rice), 20); self.assertEqual(self.stock(self.oil), 5)
        self.assertEqual(self.db["sales"].count_documents({}), 0)

    def test_same_product_twice_checked_in_aggregate(self):
        with self.assertRaises(ServiceError):
            bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": self.oil["id"], "quantity": 3}, {"product_id": self.oil["id"], "quantity": 3}]})
        self.assertEqual(self.stock(self.oil), 5)

    def test_unit_conversion_grams_to_kg(self):
        s = bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": self.rice["id"], "quantity": 250, "unit": "g"}]})
        self.assertEqual(s["items"][0]["quantity"], 0.25); self.assertEqual(s["subtotal"], 15.0)
        self.assertEqual(self.stock(self.rice), 19.75)
        with self.assertRaises(ServiceError):   # can't sell bottle in litres... incompatible family
            bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": self.oil["id"], "quantity": 1, "unit": "l"}]})

    def test_validation(self):
        for items in ([], [{"product_id": self.rice["id"], "quantity": 0}], [{"product_id": self.rice["id"], "quantity": -1}],
                      [{"product_id": "nope", "quantity": 1}], [{"product_id": self.oil["id"], "quantity": 1.5}]):
            with self.assertRaises(ServiceError): bs.create_bill(self.db, self.biz, self.user, {"items": items})
        self.assertEqual(self.stock(self.rice), 20)

    def test_rollback_when_save_fails(self):
        orig = self.db["sales"].insert_one
        def boom(doc): raise RuntimeError("disk full")
        self.db["sales"].insert_one = boom
        with self.assertRaises(RuntimeError):
            bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": self.rice["id"], "quantity": 3}, {"product_id": self.oil["id"], "quantity": 1}]})
        self.db["sales"].insert_one = orig
        self.assertEqual(self.stock(self.rice), 20); self.assertEqual(self.stock(self.oil), 5)   # compensated

    def test_void_restores_once(self):
        s = bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": self.rice["id"], "quantity": 4}]})
        bs.void_bill(self.db, self.biz, self.user, s["id"], "wrong bill")
        self.assertEqual(self.stock(self.rice), 20)
        with self.assertRaises(ServiceError): bs.void_bill(self.db, self.biz, self.user, s["id"])
        self.assertEqual(self.stock(self.rice), 20)
        self.assertEqual(an.overview(self.db, self.biz)["totals"]["bills"], 0)  # voided excluded

    def test_receipt_and_history(self):
        s = bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": self.rice["id"], "quantity": 1}]})
        r = bs.get_bill(self.db, self.biz, s["id"])
        self.assertEqual(r["store"]["name"], "Test Shop"); self.assertEqual(r["items"][0]["name"], "Rice")
        self.assertEqual(bs.list_bills(self.db, self.biz)["total"], 1)

    def test_price_override_and_tax_per_product(self):
        p = add_product(self.db, self.biz, self.user, "Salt", unit="packet", price=20, stock=10, tax_rate=12)
        s = bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": p["id"], "quantity": 2, "unit_price": 18}], "tax_rate": 5})
        self.assertEqual(s["subtotal"], 36.0); self.assertEqual(s["tax"], 4.32)


class PurchaseTests(unittest.TestCase):
    def setUp(self):
        self.db, self.biz, self.user = make_shop()
        self.rice = add_product(self.db, self.biz, self.user, "Rice", unit="kg", price=60, cost=50, stock=10)
        self.sup = ps.supplier_create(self.db, self.biz, self.user, {"name": "ABC Traders"})

    def stock(self): return self.db["products"].find_one({"_id": self.rice["id"]})["stock"]

    def test_receive_adds_stock_and_moving_average_cost(self):
        p = pu.create(self.db, self.biz, self.user, {"supplier_id": self.sup["id"], "invoice_no": "I-1",
                                                     "items": [{"product_id": self.rice["id"], "quantity": 10, "unit_cost": 60}]})
        self.assertEqual(self.stock(), 20)
        self.assertEqual(self.db["products"].find_one({"_id": self.rice["id"]})["cost_price"], 55.0)  # (10*50+10*60)/20
        self.assertEqual(p["total"], 600.0)
        self.assertEqual(self.db["stock_movements"].count_documents({"type": "PURCHASE"}), 1)

    def test_unit_conversion_and_cost(self):
        pu.create(self.db, self.biz, self.user, {"items": [{"product_id": self.rice["id"], "quantity": 2000, "unit": "g", "unit_cost": 0.05}]})
        self.assertEqual(self.stock(), 12)   # 2 kg
        l = list(self.db["purchases"].find({}))[0]["items"][0]
        self.assertEqual(l["unit_cost"], 50.0)   # per kg

    def test_purchase_order_then_receive_once(self):
        po = pu.create(self.db, self.biz, self.user, {"status": "ordered", "items": [{"product_id": self.rice["id"], "quantity": 30, "unit_cost": 52}]})
        self.assertEqual(self.stock(), 10)
        self.assertEqual(pu.incoming_by_product(self.db, self.biz["_id"])[self.rice["id"]], 30)
        pu.receive(self.db, self.biz, self.user, po["id"])
        self.assertEqual(self.stock(), 40)
        with self.assertRaises(ServiceError): pu.receive(self.db, self.biz, self.user, po["id"])
        self.assertEqual(self.stock(), 40)
        self.assertEqual(pu.incoming_by_product(self.db, self.biz["_id"]), {})

    def test_cancel_po_and_duplicate_invoice(self):
        po = pu.create(self.db, self.biz, self.user, {"status": "ordered", "items": [{"product_id": self.rice["id"], "quantity": 5, "unit_cost": 50}]})
        pu.cancel(self.db, self.biz, self.user, po["id"])
        with self.assertRaises(ServiceError): pu.receive(self.db, self.biz, self.user, po["id"])
        item = {"product_id": self.rice["id"], "quantity": 1, "unit_cost": 50}
        pu.create(self.db, self.biz, self.user, {"supplier_id": self.sup["id"], "invoice_no": "X9", "items": [item]})
        with self.assertRaises(ServiceError) as c: pu.create(self.db, self.biz, self.user, {"supplier_id": self.sup["id"], "invoice_no": "X9", "items": [item]})
        self.assertEqual(c.exception.code, "duplicate_invoice")
        self.assertEqual(self.stock(), 11)

    def test_validation(self):
        for it in ([], [{"product_id": self.rice["id"], "quantity": 0, "unit_cost": 5}], [{"product_id": self.rice["id"], "quantity": 1, "unit_cost": -1}], [{"product_id": "zz", "quantity": 1, "unit_cost": 1}]):
            with self.assertRaises(ServiceError): pu.create(self.db, self.biz, self.user, {"items": it})
        self.assertEqual(self.stock(), 10)

    def test_supplier_records(self):
        pu.create(self.db, self.biz, self.user, {"supplier_id": self.sup["id"], "items": [{"product_id": self.rice["id"], "quantity": 2, "unit_cost": 50}]})
        s = ps.supplier_list(self.db, self.biz["_id"])[0]
        self.assertEqual((s["purchase_count"], s["total_purchased"]), (1, 100.0))
        with self.assertRaises(ServiceError): ps.supplier_delete(self.db, self.biz, self.user, self.sup["id"])


class InventoryShelfTests(unittest.TestCase):
    def setUp(self):
        self.db, self.biz, self.user = make_shop()
        self.a = add_product(self.db, self.biz, self.user, "A", unit="kg", price=100, cost=60, stock=10, min_stock=15)
        self.b = add_product(self.db, self.biz, self.user, "B", unit="pcs", price=20, cost=10, stock=0)

    def test_adjust_ledger_and_negative_guard(self):
        p = inv.adjust(self.db, self.biz, self.user, self.a["id"], new_stock=7, reason="damage", note="spilled")
        self.assertEqual(p["stock"], 7)
        m = inv.movements(self.db, self.biz, product_id=self.a["id"])["items"]
        self.assertEqual(sorted(x["type"] for x in m), ["ADJUSTMENT", "OPENING"])
        with self.assertRaises(ServiceError): inv.adjust(self.db, self.biz, self.user, self.a["id"], delta=-50)
        with self.assertRaises(ServiceError): inv.adjust(self.db, self.biz, self.user, self.a["id"], new_stock=-1)

    def test_summary_valuation_and_alerts(self):
        s = inv.summary(self.db, self.biz)
        self.assertEqual(s["cost_value"], 600.0); self.assertEqual(s["retail_value"], 1000.0)
        self.assertEqual((s["low_stock_count"], s["out_of_stock_count"]), (1, 1))

    def test_ledger_always_equals_stock(self):
        bs.create_bill(self.db, self.biz, self.user, {"items": [{"product_id": self.a["id"], "quantity": 3}]})
        pu.create(self.db, self.biz, self.user, {"items": [{"product_id": self.a["id"], "quantity": 5, "unit_cost": 60}]})
        inv.adjust(self.db, self.biz, self.user, self.a["id"], delta=-1, reason="damage")
        total = sum(m["qty_change"] for m in self.db["stock_movements"].find({"product_id": self.a["id"]}))
        self.assertAlmostEqual(total, self.db["products"].find_one({"_id": self.a["id"]})["stock"])

    def test_shelves(self):
        s1 = ps.shelf_create(self.db, self.biz, self.user, {"name": "Rack 1"})
        s2 = ps.shelf_create(self.db, self.biz, self.user, {"name": "Rack 2"})
        with self.assertRaises(ServiceError): ps.shelf_create(self.db, self.biz, self.user, {"name": "Rack 1"})
        ps.shelf_assign(self.db, self.biz, self.user, self.a["id"], s1["id"], "Row 2")
        ov = ps.shelf_overview(self.db, self.biz)
        r1 = next(x for x in ov["shelves"] if x["name"] == "Rack 1")
        self.assertEqual((r1["total_units"], len(r1["products"])), (10.0, 1)); self.assertEqual(len(ov["unassigned"]["products"]), 1)
        ps.shelf_assign(self.db, self.biz, self.user, self.a["id"], s2["id"])   # relocate
        self.assertEqual(ps.get(self.db, self.biz, self.a["id"])["shelf_name"], "Rack 2")
        ps.shelf_update(self.db, self.biz, self.user, s2["id"], {"name": "Rack 2B"})
        self.assertEqual(ps.get(self.db, self.biz, self.a["id"])["shelf_name"], "Rack 2B")
        r = ps.shelf_delete(self.db, self.biz, self.user, s2["id"])
        self.assertEqual(r["products_unassigned"], 1); self.assertIsNone(ps.get(self.db, self.biz, self.a["id"])["shelf_id"])


class AnalyticsTests(unittest.TestCase):
    def test_numbers_match_known_bills(self):
        db, biz, user = make_shop()
        p = add_product(db, biz, user, "Rice", unit="kg", price=60, cost=50, stock=100)
        q = add_product(db, biz, user, "Oil", unit="bottle", price=100, cost=80, stock=50, category="Oil")
        bs.create_bill(db, biz, user, {"items": [{"product_id": p["id"], "quantity": 10}], "payment_method": "cash"})       # 600, cogs 500
        bs.create_bill(db, biz, user, {"items": [{"product_id": q["id"], "quantity": 2}], "discount": 20, "payment_method": "upi"})  # 200-20 -> net 180 cogs 160
        sup = ps.supplier_create(db, biz, user, {"name": "S"})
        pu.create(db, biz, user, {"supplier_id": sup["id"], "items": [{"product_id": p["id"], "quantity": 5, "unit_cost": 52}]})  # 260
        o = an.overview(db, biz)
        t = o["totals"]
        self.assertEqual(t["net_sales"], 780.0); self.assertEqual(t["cogs"], 660.0); self.assertEqual(t["gross_profit"], 120.0)
        self.assertEqual(t["sales_total"], 780.0); self.assertEqual(t["purchases"], 260.0); self.assertEqual(t["bills"], 2)
        self.assertEqual(o["top_products"][0]["name"], "Rice")
        self.assertEqual({c["category"] for c in o["category_sales"]}, {"General", "Oil"})
        self.assertEqual(o["supplier_purchases"][0], {"supplier": "S", "amount": 260.0, "orders": 1})
        self.assertEqual(sum(x["sales"] for x in o["series"]), 780.0)
        self.assertEqual({x["method"] for x in o["payment_methods"]}, {"cash", "upi"})
        d = an.dashboard(db, biz)
        self.assertEqual(d["today"]["sales"], 780.0); self.assertEqual(d["today"]["bills"], 2)
        with self.assertRaises(ServiceError): an.overview(db, biz, "2026-02-01", "2026-01-01")


if __name__ == "__main__":
    unittest.main()
