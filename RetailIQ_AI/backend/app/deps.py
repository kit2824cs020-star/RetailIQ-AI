from dataclasses import dataclass
from fastapi import Depends, Header
from app.database import get_db
from app.security import decode_token
from app.services import auth_service
from app.services.utils import ServiceError


@dataclass
class Ctx:
    db: object
    user: dict
    business: dict


def get_ctx(authorization: str | None = Header(default=None), db=Depends(get_db)) -> Ctx:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ServiceError(401, "Please sign in to continue.", "not_authenticated")
    claims = decode_token(authorization.split(" ", 1)[1].strip())
    user, business = auth_service.authenticate(db, claims)
    return Ctx(db, user, business)


def require_owner(ctx: Ctx = Depends(get_ctx)) -> Ctx:
    if ctx.user.get("role") != "owner":
        raise ServiceError(403, "Only the shop owner can do this.", "forbidden")
    return ctx
