"""MongoDB access. Services receive a `db` object (pymongo Database or a test double)
and address collections as db["name"]; every tenant-owned document carries business_id."""
from __future__ import annotations
from pymongo import MongoClient, ASCENDING, DESCENDING
from app import config

_client: MongoClient | None = None


def get_db():
    global _client
    if _client is None:
        _client = MongoClient(config.MONGODB_URL, serverSelectionTimeoutMS=4000, tz_aware=True)
    return _client[config.MONGODB_DB]


def ping() -> bool:
    try:
        get_db().command("ping")
        return True
    except Exception:
        return False


def ensure_indexes(db) -> None:
    """Idempotent. Every index is tenant-prefixed so isolation also keeps queries fast."""
    A, D = ASCENDING, DESCENDING
    db["users"].create_index([("email", A)], unique=True)
    db["users"].create_index([("business_id", A)])
    db["products"].create_index([("business_id", A), ("sku", A)], unique=True)
    db["products"].create_index([("business_id", A), ("name", A)])
    db["products"].create_index([("business_id", A), ("category", A)])
    db["products"].create_index([("business_id", A), ("barcode", A)], sparse=True)
    db["products"].create_index([("business_id", A), ("shelf_id", A)])
    db["sales"].create_index([("business_id", A), ("bill_no", A)], unique=True)
    db["sales"].create_index([("business_id", A), ("date", D)])
    db["purchases"].create_index([("business_id", A), ("po_no", A)], unique=True)
    db["purchases"].create_index([("business_id", A), ("date", D)])
    db["purchases"].create_index([("business_id", A), ("status", A)])
    db["stock_movements"].create_index([("business_id", A), ("product_id", A), ("created_at", D)])
    db["stock_movements"].create_index([("business_id", A), ("date", D)])
    db["suppliers"].create_index([("business_id", A), ("name", A)])
    db["shelves"].create_index([("business_id", A), ("name", A)], unique=True)
    db["forecasts"].create_index([("business_id", A), ("generated_at", D)])
    db["model_evaluations"].create_index([("business_id", A), ("created_at", D)])
    db["audit_logs"].create_index([("business_id", A), ("created_at", D)])
    db["custom_festivals"].create_index([("business_id", A), ("date", A)])
    db["scans"].create_index([("business_id", A), ("created_at", D)])
    db["counters"].create_index([("business_id", A), ("name", A)], unique=True)
