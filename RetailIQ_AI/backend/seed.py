"""Create a DEMO account with realistic synthetic history.
Usage:  python seed.py --category grocery --email demo@smartgrocery.ai --password Demo@12345 --days 150 --reset
Everything is generated through the real billing/purchase services, so stock & analytics are consistent."""
import argparse
from app.database import get_db, ensure_indexes
from app.seed_data import seed_demo
from app import categories

ap = argparse.ArgumentParser()
ap.add_argument("--category", default="grocery", choices=list(categories.CATEGORIES))
ap.add_argument("--email", default="demo@smartgrocery.ai")
ap.add_argument("--password", default="Demo@12345")
ap.add_argument("--days", type=int, default=150)
ap.add_argument("--name", default=None)
ap.add_argument("--reset", action="store_true", help="delete an existing account with this email (and its business data) first")
a = ap.parse_args()
db = get_db(); ensure_indexes(db)
if a.reset:
    u = db["users"].find_one({"email": a.email.lower()})
    if u:
        bid = u["business_id"]
        for c in ("products", "sales", "purchases", "stock_movements", "suppliers", "shelves", "forecasts", "model_evaluations",
                  "audit_logs", "custom_festivals", "scans", "counters", "users"):
            db[c].delete_many({"business_id": bid})
        db["businesses"].delete_one({"_id": bid})
        print("Removed previous demo account.")
r = seed_demo(db, a.category, a.email, a.password, a.days, a.name)
print(f"Seeded {r['products']} products and {r['bills']} bills.\nLogin: {r['email']} / {r['password']}")
