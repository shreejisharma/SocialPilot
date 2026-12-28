"""Accounts: PBKDF2 password hashing and HS256 JWT, stdlib only (no extra dependencies)."""
import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.core.database import get_db
from app.models import User


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)
    return base64.b64encode(salt + dk).decode()


def verify_password(pw: str, stored: str) -> bool:
    raw = base64.b64decode(stored.encode())
    salt, dk = raw[:16], raw[16:]
    return hmac.compare_digest(dk, hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000))


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_token(user_id: int) -> str:
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps({"sub": user_id, "exp": int(time.time()) + settings.jwt_expire_hours * 3600}).encode())
    sig = _b64(hmac.new(settings.jwt_secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{sig}"


def read_token(token: str) -> int:
    try:
        head, body, sig = token.split(".")
        good = _b64(hmac.new(settings.jwt_secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            raise ValueError("bad signature")
        data = json.loads(_unb64(body))
        if data["exp"] < time.time():
            raise ValueError("expired")
        return int(data["sub"])
    except Exception as exc:
        raise HTTPException(401, "Invalid or expired login") from exc


def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Login required")
    user = db.get(User, read_token(authorization.split(" ", 1)[1]))
    if not user:
        raise HTTPException(401, "Account not found")
    return user
