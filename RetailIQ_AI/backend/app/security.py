"""Password hashing (stdlib scrypt) and JWT helpers."""
import base64
import hashlib
import hmac
import os
from datetime import timedelta

import jwt  # PyJWT

from app import config
from app.services.utils import now_dt, ServiceError

_N, _R, _P = 2 ** 14, 8, 1


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return "scrypt$%d$%s$%s" % (_N, base64.b64encode(salt).decode(), base64.b64encode(dk).decode())


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, salt_b64, dk_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt, expected = base64.b64decode(salt_b64), base64.b64decode(dk_b64)
        dk = hashlib.scrypt(password.encode(), salt=salt, n=int(n), r=_R, p=_P, dklen=len(expected))
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


def create_token(user_id: str, business_id: str, role: str, token_version: int) -> str:
    now = now_dt()
    payload = {"sub": user_id, "bid": business_id, "role": role, "tv": token_version,
               "iat": now, "exp": now + timedelta(hours=config.JWT_EXPIRE_HOURS)}
    return jwt.encode(payload, config.jwt_secret(), algorithm=config.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, config.jwt_secret(), algorithms=[config.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise ServiceError(401, "Session expired. Please sign in again.", "token_expired")
    except jwt.PyJWTError:
        raise ServiceError(401, "Invalid authentication token.", "token_invalid")
