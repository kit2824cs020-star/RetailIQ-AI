from app.services.utils import new_id, now_iso


def log(db, business_id: str, user: dict | None, action: str, entity: str, entity_id: str | None = None,
        detail: dict | None = None) -> None:
    """Append-only audit trail for stock, billing and security-relevant operations."""
    try:
        db["audit_logs"].insert_one({
            "_id": new_id(), "business_id": business_id,
            "user_id": (user or {}).get("_id") or (user or {}).get("id"),
            "user_name": (user or {}).get("name"), "action": action, "entity": entity,
            "entity_id": entity_id, "detail": detail or {}, "created_at": now_iso()})
    except Exception:  # auditing must never break a business transaction
        pass
