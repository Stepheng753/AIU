"""Password hashing, JWTs and the request dependencies that use them."""
import logging
import time

import bcrypt
import jwt
from fastapi import Depends, Request

from .config import settings
from .db import fetch_one
from .errors import ApiError

log = logging.getLogger("aiu")

TOKEN_LIFETIME_SECONDS = 7 * 24 * 60 * 60


def _password_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("password must be a string")
    # bcrypt only uses the first 72 bytes (same as the previous Node implementation)
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt(10, prefix=b"2b")).decode()


def check_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(_password_bytes(password), password_hash.encode())


def is_admin(user: dict) -> bool:
    return user["email"] == settings.admin_email


def public_user(user: dict) -> dict:
    return {"id": user["id"], "name": user["name"], "email": user["email"], "isAdmin": is_admin(user)}


def sign_token(user: dict) -> str:
    now = int(time.time())
    claims = {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "tv": user["token_version"],
        "iat": now,
        "exp": now + TOKEN_LIFETIME_SECONDS,
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def verify_token(token: str) -> dict | None:
    """Checks against the database so deactivation and password resets apply immediately."""
    try:
        decoded = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    user_id = decoded.get("id")
    if not isinstance(user_id, int):
        return None
    user = fetch_one(
        "SELECT id, name, email, status, token_version FROM users WHERE id = ?", (user_id,)
    )
    if not user or user["status"] != "approved" or user["token_version"] != (decoded.get("tv") or 0):
        return None
    return user


def current_user(request: Request) -> dict:
    parts = request.headers.get("authorization", "").split(" ")
    token = parts[1] if len(parts) > 1 else ""
    if not token:
        raise ApiError(401, "Access denied")
    try:
        user = verify_token(token)
    except Exception:
        log.exception("Authentication error")
        raise ApiError(500, "Internal server error") from None
    if not user:
        raise ApiError(403, "Invalid token")
    return user


def admin_user(user: dict = Depends(current_user)) -> dict:
    if not is_admin(user):
        raise ApiError(403, "Admin access required")
    return user
