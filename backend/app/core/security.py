"""JWT tokens, OTP hashing and the FastAPI auth dependencies.

The token is accepted either as `Authorization: Bearer <jwt>` (API clients, the bot)
or as the httpOnly `cp_token` cookie the web app sets.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Cookie, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.models import User

ALGO = "HS256"
COOKIE_NAME = "cp_token"


def create_token(user_id: int) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(days=s.jwt_expiry_days)}
    return jwt.encode(payload, s.jwt_secret, algorithm=ALGO)


def decode_token(token: str) -> int | None:
    try:
        return int(jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGO])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def new_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str, email: str) -> str:
    """Keyed hash so a leaked DB row can't be brute-forced offline without the secret."""
    key = get_settings().jwt_secret.encode()
    return hmac.new(key, f"{email.lower()}:{code}".encode(), hashlib.sha256).hexdigest()


def _token_from(authorization: str | None, cookie: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return cookie


def optional_user(
    authorization: str | None = Header(None),
    cp_token: str | None = Cookie(None),
    db: Session = Depends(get_db),
) -> User | None:
    token = _token_from(authorization, cp_token)
    if not token:
        return None
    user_id = decode_token(token)
    return db.get(User, user_id) if user_id else None


def current_user(user: User | None = Depends(optional_user)) -> User:
    if not user:
        raise HTTPException(401, "Log in to continue")
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admins only")
    return user
