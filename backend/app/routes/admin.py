from fastapi import APIRouter, Depends

from ..db import execute, fetch_all, fetch_one
from ..errors import ApiError
from ..security import admin_user, hash_password, is_admin
from .common import blank, guard, json_body

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(admin_user)])

LISTED = "id, name, email, status, created_at"


@router.get("/users")
def list_users():
    with guard("Error listing users"):
        return fetch_all(f"SELECT {LISTED} FROM users ORDER BY created_at ASC, id ASC")


@router.put("/users/{user_id}")
def update_user(user_id: str, admin: dict = Depends(admin_user), body=Depends(json_body)):
    """Body: { status?: 'approved' | 'deactivated', password?: string }"""
    with guard("Error updating user"):
        if body is None:
            raise TypeError("request has no JSON body")
        data = body if isinstance(body, dict) else {}
        password = data.get("password")

        user = fetch_one("SELECT id, email FROM users WHERE id = ?", (user_id,))
        if not user:
            raise ApiError(404, "User not found")

        if "status" not in data and blank(password):
            raise ApiError(400, "No fields to update")
        if "status" in data and data["status"] not in ("approved", "deactivated"):
            raise ApiError(400, "Invalid status")
        if data.get("status") == "deactivated" and is_admin(user):
            raise ApiError(400, "The admin account cannot be deactivated")

        if "status" in data:
            execute(
                "UPDATE users SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (data["status"], user["id"]),
            )
        if not blank(password):
            password_hash = hash_password(password)
            # Bumping token_version signs the user out everywhere. Skipped for the admin's own session.
            bump = 0 if user["id"] == admin["id"] else 1
            execute(
                "UPDATE users SET password_hash = ?, token_version = token_version + ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (password_hash, bump, user["id"]),
            )

        return fetch_one(f"SELECT {LISTED} FROM users WHERE id = ?", (user["id"],))


@router.delete("/users/{user_id}")
def reject_request(user_id: str):
    """Rejects (deletes) a pending request."""
    with guard("Error rejecting request"):
        _, changes = execute("DELETE FROM users WHERE id = ? AND status = 'pending'", (user_id,))
        if not changes:
            raise ApiError(404, "Pending request not found")
        return {"success": True}


# Unknown admin paths still require an admin before answering 404
@router.api_route("", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
@router.api_route("/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def unknown():
    raise ApiError(404, "Not found")
