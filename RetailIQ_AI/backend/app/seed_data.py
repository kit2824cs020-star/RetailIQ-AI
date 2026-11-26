"""Demo data generator. Creates a realistic shop for any category and simulates N days of
bills + restocking THROUGH THE REAL SERVICES, so stock, ledger, analytics and forecasts are
internally consistent. Seeded data is synthetic (clearly a demo) — never mixed with real shops
because it lives under its own demo account."""
from __future__ import annotations
import random
from datetime import datetime, time, timedelta, timezone
from app.services import auth_service, billing_service, product_service, purchase_service, festival_service
from app.services.utils import today, _tz

# (name, category, unit, cost, price, min_stock, avg_daily_units, attributes, shelf_life_days)
GROCERY = [
    ("Raw Rice (Ponni)", "Rice & Grains", "kg", 48, 58, 40, 14, {"brand": "Local"}, 365),
    ("Basmati Rice", "Rice & Grains", "kg", 92, 115, 20, 5, {"brand": "India Gate"}, 365),
    ("Toor Dal", "Pulses", "kg", 118, 140, 15, 4.5, {"brand": "Local"}, 270),
    ("Urad Dal", "Pulses", "kg", 105, 128, 12, 3, {"brand": "Local"}, 270),
    ("Moong Dal", "Pulses", "kg", 98, 118, 10, 2.2, {}, 270),
    ("Sugar", "Staples", "kg", 38, 46, 30, 9, {}, 540),
    ("Jaggery (Vellam)", "Staples", "kg", 55, 70, 8, 1.4, {}, 180),
    ("Sunflower Oil 1L", "Oil & Ghee", "bottle", 118, 138, 20, 7, {"brand": "Gold Winner"}, 270),
    ("Gingelly Oil 500ml", "Oil & Ghee", "bottle", 165, 195, 8, 1.6, {"brand": "Idhayam"}, 270),
    ("Ghee 500g", "Oil & Ghee", "packet", 265, 305, 8, 1.8, {"brand": "Aavin"}, 150),
    ("Milk 500ml", "Dairy", "packet", 23, 27, 40, 38, {"brand": "Aavin"}, 3),
    ("Curd 500g", "Dairy", "packet", 26, 32, 20, 12, {"brand": "Aavin"}, 6),
    ("Tea Powder 250g", "Beverages", "packet", 82, 98, 12, 3.4, {"brand": "Tata Tea"}, 365),
    ("Coffee Powder 200g", "Beverages", "packet", 118, 140, 8, 1.7, {"brand": "Bru"}, 365),
    ("Cold Drink 600ml", "Beverages", "bottle", 28, 36, 24, 10, {"brand": "Coca-Cola"}, 120),
    ("Biscuit Pack", "Snacks", "packet", 8, 10, 40, 22, {"brand": "Parle-G"}, 150),
    ("Potato Chips", "Snacks", "packet", 16, 20, 25, 9, {"brand": "Lays"}, 90),
    ("Instant Noodles", "Snacks", "packet", 11, 14, 30, 11, {"brand": "Maggi"}, 200),
    ("Turmeric Powder 100g", "Spices", "packet", 24, 32, 10, 2.1, {}, 365),
    ("Chilli Powder 200g", "Spices", "packet", 52, 68, 10, 2.4, {}, 365),
    ("Salt 1kg", "Staples", "packet", 14, 20, 25, 7, {"brand": "Tata Salt"}, 730),
    ("Wheat Flour (Atta) 5kg", "Rice & Grains", "packet", 205, 238, 8, 2.2, {"brand": "Aashirvaad"}, 120),
    ("Rava (Sooji)", "Rice & Grains", "kg", 42, 52, 10, 2.0, {}, 180),
    ("Cashew Nuts", "Staples", "kg", 640, 760, 3, 0.55, {}, 240),
    ("Raisins", "Staples", "kg", 280, 340, 3, 0.45, {}, 240),
    ("Coconut", "Staples", "pcs", 20, 28, 20, 14, {}, 20),
    ("Bath Soap", "Personal Care", "pcs", 28, 36, 25, 8, {"brand": "Lifebuoy"}, 730),
    ("Detergent Powder 1kg", "Household", "packet", 88, 108, 10, 2.5, {"brand": "Surf Excel"}, 730),
    ("Toothpaste", "Personal Care", "pcs", 62, 78, 12, 3, {"brand": "Colgate"}, 730),
    ("Cooking Gas Lighter", "Household", "pcs", 38, 55, 5, 0.3, {}, None),
]


def _c(rows):  # compact helper for the smaller catalogs
    return rows


CLOTHING = [("Cotton Shirt", "Men", "pcs", 380, 699, 6, .9, {"size": "M", "color": "Blue", "fabric": "Cotton", "brand": "Urban"}, None),
            ("Cotton Shirt", "Men", "pcs", 380, 699, 6, .8, {"size": "L", "color": "Blue", "fabric": "Cotton", "brand": "Urban"}, None),
            ("Silk Saree", "Sarees", "pcs", 1900, 3200, 3, .35, {"size": "Free Size", "color": "Maroon", "fabric": "Silk"}, None),
            ("Kids Frock", "Kids", "pcs", 260, 480, 5, .6, {"size": "S", "color": "Pink", "fabric": "Cotton"}, None),
            ("Denim Jeans", "Men", "pcs", 620, 1199, 5, .7, {"size": "L", "color": "Black", "fabric": "Denim", "brand": "Denim Co"}, None),
            ("Kurti", "Women", "pcs", 290, 549, 6, .9, {"size": "M", "color": "Green", "fabric": "Rayon"}, None)]
FOOTWEAR = [("Running Shoes", "Sports", "pair", 850, 1599, 4, .6, {"size": "8", "color": "Black", "brand": "Sprint"}, None),
            ("Running Shoes", "Sports", "pair", 850, 1599, 4, .5, {"size": "9", "color": "Black", "brand": "Sprint"}, None),
            ("Leather Sandals", "Men", "pair", 420, 799, 5, .7, {"size": "9", "color": "Brown", "brand": "Walkway"}, None),
            ("Rubber Slippers", "Slippers", "pair", 80, 149, 12, 2.4, {"size": "8", "color": "Blue", "brand": "Flite"}, None),
            ("School Shoes", "Kids", "pair", 360, 649, 6, .8, {"size": "5", "color": "Black", "brand": "Bata"}, None)]
ELECTRONICS = [("Smartphone 128GB", "Mobiles", "pcs", 11800, 13999, 3, .35, {"brand": "Vivo", "model": "Y200", "warranty_months": 12}, None),
               ("USB-C Cable", "Accessories", "pcs", 60, 199, 15, 1.8, {"brand": "Boat", "model": "Rugged", "warranty_months": 6}, None),
               ("Bluetooth Speaker", "Audio", "pcs", 780, 1499, 5, .4, {"brand": "JBL", "model": "Go 3", "warranty_months": 12}, None),
               ("Power Bank 10000mAh", "Accessories", "pcs", 640, 1099, 6, .6, {"brand": "Mi", "model": "PB10", "warranty_months": 6}, None),
               ("LED TV 32in", "Televisions", "pcs", 8900, 11499, 2, .12, {"brand": "Samsung", "model": "T4010", "warranty_months": 24}, None)]
PHARMACY = [("Paracetamol 500mg", "Tablets", "strip", 11, 15, 40, 9, {"batch_no": "PC2401", "manufacturer": "Micro Labs", "generic_name": "Paracetamol", "schedule": "OTC"}, 540),
            ("Cough Syrup 100ml", "Syrups", "bottle", 62, 88, 10, 1.8, {"batch_no": "CS118", "manufacturer": "Dabur", "schedule": "OTC"}, 365),
            ("ORS Sachet", "First Aid", "pcs", 14, 21, 30, 5, {"batch_no": "OR552", "manufacturer": "Electral"}, 400),
            ("Vitamin C Tablets", "Vitamins", "strip", 28, 42, 15, 2.4, {"batch_no": "VC771", "manufacturer": "Limcee"}, 420),
            ("Bandage Roll", "First Aid", "pcs", 18, 30, 12, 1.4, {"batch_no": "BR204", "manufacturer": "Johnson"}, 900)]
BAKERY = [("Black Forest Cake 500g", "Cakes", "pcs", 220, 380, 4, 2.6, {"flavour": "Chocolate"}, 3),
          ("Milk Bread", "Bread & Buns", "pcs", 28, 40, 15, 16, {}, 3),
          ("Butter Biscuits 250g", "Biscuits", "packet", 55, 80, 10, 5, {}, 30),
          ("Veg Puff", "Snacks", "pcs", 9, 18, 20, 18, {}, 2),
          ("Plum Cake 400g", "Cakes", "pcs", 150, 260, 5, 1.8, {"flavour": "Fruit"}, 14)]
STATIONERY = [("Ruled Notebook 200pg", "Notebooks", "pcs", 38, 60, 20, 7, {"brand": "Classmate", "pack_size": "1"}, None),
              ("Ball Pen Blue", "Pens & Pencils", "pcs", 4, 10, 60, 22, {"brand": "Reynolds", "color": "Blue"}, None),
              ("A4 Paper Ream", "Paper", "pcs", 235, 300, 6, .9, {"brand": "JK"}, None),
              ("Geometry Box", "School", "pcs", 62, 110, 8, 1.1, {"brand": "Camlin"}, None),
              ("School Bag", "School Bags", "pcs", 380, 650, 4, .4, {"brand": "Wildcraft"}, None)]
COSMETICS = [("Face Wash 100ml", "Skincare", "pcs", 95, 175, 8, 2.4, {"brand": "Himalaya", "batch_no": "FW009"}, 600),
             ("Lipstick", "Makeup", "pcs", 140, 299, 6, 1.5, {"brand": "Lakme", "shade": "Rose"}, 700),
             ("Hair Oil 200ml", "Hair Care", "bottle", 78, 130, 10, 2.8, {"brand": "Parachute"}, 700),
             ("Perfume 100ml", "Fragrance", "pcs", 260, 499, 4, .7, {"brand": "Fogg"}, 900),
             ("Moisturizer 200ml", "Skincare", "pcs", 120, 220, 6, 1.4, {"brand": "Nivea"}, 600)]
HARDWARE = [("Hammer 500g", "Tools", "pcs", 160, 280, 4, .4, {"brand": "Taparia", "material": "Steel"}, None),
            ("PVC Pipe 1in (3m)", "Plumbing", "pcs", 140, 230, 8, 1.2, {"brand": "Supreme", "size_spec": "1 inch"}, None),
            ("LED Bulb 9W", "Electrical", "pcs", 55, 110, 20, 4.5, {"brand": "Philips"}, None),
            ("Wall Paint 4L", "Paints", "pcs", 980, 1450, 3, .35, {"brand": "Asian Paints"}, None),
            ("Screws Assorted Box", "Fasteners", "box", 85, 150, 8, .9, {"material": "Steel"}, None)]
FRUITS = [("Tomato", "Vegetables", "kg", 22, 34, 20, 18, {"grade": "A"}, 6),
          ("Onion", "Vegetables", "kg", 24, 36, 30, 22, {"grade": "A"}, 20),
          ("Banana (Robusta)", "Fruits", "dozen", 36, 55, 10, 8, {"grade": "A"}, 5),
          ("Apple", "Fruits", "kg", 130, 180, 8, 5, {"grade": "A"}, 12),
          ("Coriander Leaves", "Leafy Greens", "packet", 6, 12, 15, 14, {}, 3)]
SUPERMARKET = GROCERY[:14] + CLOTHING[:0]
CATALOGS = {"grocery": GROCERY, "supermarket": GROCERY, "fruits_veg": FRUITS, "clothing": CLOTHING, "footwear": FOOTWEAR,
            "electronics": ELECTRONICS, "pharmacy": PHARMACY, "bakery": BAKERY, "stationery": STATIONERY,
            "cosmetics": COSMETICS, "hardware": HARDWARE, "general": GROCERY[:12], "other": GROCERY[:8]}
SUPPLIERS = [("Sri Murugan Wholesale", 2), ("Lakshmi Traders", 3), ("Annai Distributors", 1)]
SHELVES = ["Aisle 1 – Staples", "Aisle 2 – Packaged", "Cold Rack", "Counter Display", "Back Store"]


def seed_demo(db, category="grocery", email="demo@smartgrocery.ai", password="Demo@12345", days=150,
              business_name=None, rng_seed=7):
    rng = random.Random(rng_seed)
    names = {"grocery": "Belcia Grocery Store", "clothing": "Belcia Fashion Studio", "electronics": "Belcia Electronics"}
    session = auth_service.register(db, {"business_name": business_name or names.get(category, f"Belcia {category.title()}"),
                                         "owner_name": "Demo Owner", "email": email, "password": password, "category": category,
                                         "phone": "9876543210", "address": "12, Main Bazaar, Chennai, Tamil Nadu"})
    biz = db["businesses"].find_one({"_id": session["business"]["id"]})
    user = db["users"].find_one({"_id": session["user"]["id"]})
    t0 = today() - timedelta(days=days)
    sup_ids = [(product_service.supplier_create(db, biz, user, {"name": n, "lead_time_days": lt, "phone": "9000000000"})["id"], lt) for n, lt in SUPPLIERS]
    shelf_ids = [product_service.shelf_create(db, biz, user, {"name": n})["id"] for n in SHELVES[:4]]
    catalog = CATALOGS[category]
    products = []
    for i, (name, cat, unit, cost, price, mn, mean, attrs, life) in enumerate(catalog):
        sid, lt = sup_ids[i % len(sup_ids)]
        p = product_service.create(db, biz, user, {
            "name": name, "category": cat, "unit": unit, "cost_price": cost, "selling_price": price, "min_stock": mn,
            "max_stock": round(mn * 5), "supplier_id": sid, "lead_time_days": lt, "attributes": attrs,
            "shelf_id": shelf_ids[i % len(shelf_ids)], "stock": 0,
            "expiry_date": None, "tax_rate": 5 if category in ("grocery", "supermarket") and unit not in ("bottle",) else None})
        products.append({"id": p["id"], "name": name, "unit": unit, "mean": mean, "min": mn, "life": life, "cost": cost, "sid": sid,
                         "cat": cat, "lead": lt})
    # opening purchase 'days' ago so every unit of stock has a ledger entry
    def receive(day, rows):
        purchase_service.create(db, biz, user, {"items": [{"product_id": r["id"], "quantity": r["qty"], "unit": r["unit"], "unit_cost": r["cost"],
                                                          "expiry_date": (day + timedelta(days=r["life"])).isoformat() if r["life"] else None}
                                                         for r in rows],
                                                "supplier_id": rows[0]["sid"], "date": day.isoformat()}, when_date=day)
    for sid in {r["sid"] for r in products}:
        rows = [{**r, "qty": max(round(r["mean"] * 12), r["min"] * 2) if r["unit"] not in ("pcs", "pair", "packet", "bottle", "box", "strip", "dozen") else float(max(round(r["mean"] * 12), r["min"] * 2))} for r in products if r["sid"] == sid]
        receive(t0, rows)
    pending: dict = {}
    prod_obj = {p["id"]: p for p in products}
    occ = festival_service.occurrences(db, biz)
    fam = {pid: None for pid in prod_obj}
    for day_i in range(days):
        d = t0 + timedelta(days=day_i + 1)
        arrivals = [x for x in pending.pop(d, [])]
        if arrivals:
            by_s: dict = {}
            for r in arrivals:
                by_s.setdefault(r["sid"], []).append(r)
            for rows in by_s.values():
                receive(d, rows)
        wd = 1.35 if d.weekday() in (5, 6) else 1.0
        # day-level demand multiplier per product (weekday + festival)
        mult = {}
        for pid, p in prod_obj.items():
            m = wd
            probe = {"name": p["name"], "category": p["cat"]}
            for o in occ:
                if festival_service.matches(probe, o):
                    w = festival_service.weight(o, d)
                    if w > 0:
                        m *= 1 + o["prior_uplift"] * w * rng.uniform(0.7, 1.3)
            mult[pid] = m
        ids = list(prod_obj)
        wts = [prod_obj[i]["mean"] * mult[i] for i in ids]
        total_units_target = sum(wts)
        n_bills = max(3, int(rng.gauss(14, 3) * (1.2 if wd > 1 else 1)))
        for _ in range(n_bills):
            k = rng.choice([1, 1, 2, 2, 3, 4])
            chosen = set(rng.choices(ids, weights=wts, k=k))
            items = []
            for pid in chosen:
                p = prod_obj[pid]
                avg_line = max(p["mean"] * mult[pid] * 1.0 / max(n_bills * k / max(len(ids), 1) * 0.55, 0.4), 0.25)
                if p["unit"] in ("kg", "l"):
                    q = round(max(0.25, rng.gauss(min(avg_line, 4), 0.6)) * 4) / 4
                else:
                    q = float(max(1, round(rng.gauss(min(avg_line, 5), 1))))
                cur = db["products"].find_one({"_id": pid})
                q = min(q, cur["stock"])
                if q > 0:
                    items.append({"product_id": pid, "quantity": q, "unit": p["unit"]})
            if not items:
                continue
            hh = rng.choice([8, 9, 10, 11, 12, 16, 17, 18, 19, 20]); mm = rng.randint(0, 59)
            when = datetime.combine(d, time(hh, mm), tzinfo=_tz()).astimezone(timezone.utc)
            try:
                billing_service.create_bill(db, biz, user, {"items": items, "payment_method": rng.choice(["cash", "cash", "upi", "card"]),
                                                           "discount": 0}, source="pos", when=when)
            except Exception:
                continue
        # simple restock behaviour: order when stock under minimum
        for pid, p in prod_obj.items():
            cur = db["products"].find_one({"_id": pid})
            if cur["stock"] <= p["min"] and not any(x["id"] == pid for lst in pending.values() for x in lst):
                qty = max(p["mean"] * 12, p["min"] * 2)
                qty = float(round(qty)) if p["unit"] in ("pcs", "pair", "packet", "bottle", "box", "strip", "dozen") else round(qty, 1)
                pending.setdefault(d + timedelta(days=p["lead"]), []).append({**p, "qty": qty})
    return {"email": email, "password": password, "business_id": biz["_id"], "category": category,
            "products": len(products), "bills": db["sales"].count_documents({"business_id": biz["_id"]})}
