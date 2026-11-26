import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.fakemongo import FakeDB
from app.services import auth_service, product_service as ps


def make_shop(category="grocery", email="owner@x.com", name="Test Shop", db=None):
    db = db if db is not None else FakeDB()
    s = auth_service.register(db, {"business_name": name, "owner_name": "Owner", "email": email, "password": "Passw0rd!x",
                                   "category": category, "phone": "9", "address": "Chennai"})
    biz = db["businesses"].find_one({"_id": s["business"]["id"]})
    user = db["users"].find_one({"_id": s["user"]["id"]})
    return db, biz, user


def add_product(db, biz, user, name="Rice", unit="kg", price=60, cost=50, stock=100, **kw):
    return ps.create(db, biz, user, {"name": name, "unit": unit, "selling_price": price, "cost_price": cost, "stock": stock, **kw})
