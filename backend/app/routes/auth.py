import logging
import sqlite3
import threading

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from .. import mailer
from ..config import settings
from ..db import execute, fetch_one
from ..errors import ApiError
from ..security import (check_password, current_user, hash_password, is_admin, public_user,
                        sign_token)
from .common import blank, fields, guard, json_body, text_value

log = logging.getLogger("aiu")
router = APIRouter(prefix="/api/auth", tags=["auth"])

USER_COLUMNS = "id, name, email, password_hash, status, token_version"


def _notify_admin(user: dict) -> None:
    try:
        mailer.send_email(
            settings.admin_email,
            "New AIU access request",
            f"{user['name']} ({user['email']}) requested access.\n\n"
            f"Approve or reject it under Admin: {settings.public_url}",
        )
    except Exception as err:
        log.error("Failed to send access request email: %s", err)


@router.post("/register", status_code=201)
def register(body=Depends(json_body)):
    with guard("Registration error", "Failed to register user (email might already exist)"):
        name, email, password = fields(body, "name", "email", "password")
        if blank(name) or blank(email) or blank(password):
            raise ApiError(400, "Name, email, and password required")

        email = email.strip().lower()
        password_hash = hash_password(password)

        # The admin has nobody to approve them
        status = "approved" if email == settings.admin_email else "pending"
        try:
            user_id, _ = execute(
                "INSERT INTO users (name, email, password_hash, status) VALUES (?, ?, ?, ?)",
                (text_value(name), email, password_hash, status),
            )
        except sqlite3.IntegrityError:
            log.warning("Registration rejected: email already exists")
            raise ApiError(500, "Failed to register user (email might already exist)") from None

        user = fetch_one(
            "SELECT id, name, email, status, created_at FROM users WHERE id = ?", (user_id,)
        )
        if status == "pending":
            # Not awaited: a mail problem must not fail or slow the registration
            threading.Thread(target=_notify_admin, args=(user,), daemon=True).start()
        return JSONResponse(user, 201)


@router.post("/login")
def login(body=Depends(json_body)):
    with guard("Login error"):
        email, password = fields(body, "email", "password")
        if blank(email) or blank(password):
            raise ApiError(400, "Email and password required")

        user = fetch_one(
            f"SELECT {USER_COLUMNS} FROM users WHERE email = ?", (email.strip().lower(),)
        )
        if not user or not check_password(password, user["password_hash"]):
            raise ApiError(400, "Invalid credentials")
        if user["status"] == "pending":
            raise ApiError(403, "Your account is awaiting admin approval")
        if user["status"] != "approved":
            raise ApiError(403, "Your account has been deactivated")

        return {"token": sign_token(user), "user": public_user(user)}


@router.get("/me")
def get_me(user: dict = Depends(current_user)):
    return public_user(user)


@router.put("/me")
def update_me(user: dict = Depends(current_user), body=Depends(json_body)):
    with guard("Error updating user profile"):
        if body is None:
            raise TypeError("request has no JSON body")
        data = body if isinstance(body, dict) else {}
        user_id = user["id"]

        existing = fetch_one(f"SELECT {USER_COLUMNS} FROM users WHERE id = ?", (user_id,))
        if not existing:
            raise ApiError(404, "User not found")

        updates, params = [], []

        if "name" in data:
            name = data["name"].strip()
            if not name:
                raise ApiError(400, "Name cannot be empty")
            updates.append("name = ?")
            params.append(name)

        if "email" in data:
            email = data["email"].strip().lower()
            if not email:
                raise ApiError(400, "Email cannot be empty")
            # Admin rights follow the email, so it can't be claimed or given up here
            if email != existing["email"] and (is_admin(existing) or email == settings.admin_email):
                raise ApiError(400, "The admin email cannot be changed or claimed")
            if fetch_one("SELECT id FROM users WHERE email = ? AND id != ?", (email, user_id)):
                raise ApiError(400, "Email is already in use")
            updates.append("email = ?")
            params.append(email)

        if "password" in data and data["password"] != "":
            updates.append("password_hash = ?")
            params.append(hash_password(data["password"]))

        if not updates:
            raise ApiError(400, "No fields to update")

        updates.append("updated_at = CURRENT_TIMESTAMP")
        # Column names above are fixed strings; every value is bound
        execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", (*params, user_id))

        updated = fetch_one(f"SELECT {USER_COLUMNS} FROM users WHERE id = ?", (user_id,))
        return {"token": sign_token(updated), "user": public_user(updated)}
