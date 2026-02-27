from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import ACCESS_EXPIRE_MINUTES, JWT_SECRET, REFRESH_EXPIRE_DAYS
from app.errors import ApiError


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(user_id: str) -> str:
    exp = _now() + timedelta(minutes=ACCESS_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": user_id, "type": "access", "exp": exp, "iat": _now()},
        JWT_SECRET,
        algorithm="HS256",
    )


def create_refresh_token(user_id: str) -> str:
    exp = _now() + timedelta(days=REFRESH_EXPIRE_DAYS)
    return jwt.encode(
        {"sub": user_id, "type": "refresh", "exp": exp, "iat": _now()},
        JWT_SECRET,
        algorithm="HS256",
    )


def verify_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError("TOKEN_EXPIRED", "Токен истёк", status_code=401)
    except jwt.InvalidTokenError:
        raise ApiError("TOKEN_INVALID", "Невалидный токен", status_code=401)
    if payload.get("type") != "access":
        raise ApiError("TOKEN_INVALID", "Невалидный токен", status_code=401)
    return payload


def verify_refresh_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError("REFRESH_TOKEN_INVALID", "Refresh токен истёк или невалиден", status_code=401)
    except jwt.InvalidTokenError:
        raise ApiError("REFRESH_TOKEN_INVALID", "Refresh токен истёк или невалиден", status_code=401)
    if payload.get("type") != "refresh":
        raise ApiError("REFRESH_TOKEN_INVALID", "Refresh токен истёк или невалиден", status_code=401)
    return payload
