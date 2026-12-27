import time

import bcrypt
import jwt

from app.db import execute, fetch_one

from .conftest import ADMIN, SECRET


def test_register_returns_user_without_hash(api):
    res = api.register("  Testy@Test.com ", name="Testy")
    assert res.status_code == 201
    body = res.json()
    assert set(body) == {"id", "name", "email", "status", "created_at"}
    assert (body["name"], body["email"], body["status"]) == ("Testy", "testy@test.com", "pending")
    assert len(body["created_at"]) == len("2026-01-01 00:00:00")


def test_duplicate_email_is_a_500_with_message(api):
    api.register("a@test.com")
    res = api.register("a@test.com")
    assert res.status_code == 500
    assert res.json() == {"error": "Failed to register user (email might already exist)"}


def test_register_requires_all_fields(client):
    res = client.post("/api/auth/register", json={"email": "a@test.com"})
    assert (res.status_code, res.json()) == (400, {"error": "Name, email, and password required"})


def test_password_hash_and_token_format(api):
    headers, token = api.approved_user("t@test.com", name="Tess")
    stored = fetch_one("SELECT password_hash FROM users WHERE email = 't@test.com'")
    assert stored["password_hash"].startswith("$2b$10$")

    claims = jwt.decode(token, SECRET, algorithms=["HS256"])
    assert list(claims) == ["id", "name", "email", "tv", "iat", "exp"]
    assert claims["exp"] - claims["iat"] == 7 * 24 * 3600


def test_existing_node_hash_and_token_still_work(client):
    """A $2b$ hash and a token signed with the shared secret, as the Node server made them."""
    password_hash = bcrypt.hashpw(b"old-password", bcrypt.gensalt(10)).decode()
    user_id, _ = execute(
        "INSERT INTO users (name, email, password_hash) VALUES ('Old', 'old@test.com', ?)",
        (password_hash,),
    )
    now = int(time.time())
    token = jwt.encode(
        {"id": user_id, "name": "Old", "email": "old@test.com", "tv": 0, "iat": now, "exp": now + 60},
        SECRET, algorithm="HS256",
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    login = client.post("/api/auth/login", json={"email": "old@test.com", "password": "old-password"})
    assert login.status_code == 200


def test_passwords_are_truncated_to_72_bytes(api):
    api.register(ADMIN, password="x" * 100)
    assert api.login(ADMIN, "x" * 72 + "other").status_code == 200
    assert api.login(ADMIN, "x" * 71).status_code == 400


def test_login_failures(api):
    api.register("p@test.com")
    assert api.login("p@test.com", "wrong").json() == {"error": "Invalid credentials"}
    assert api.login("nobody@test.com").status_code == 400
    pending = api.login("p@test.com")
    assert (pending.status_code, pending.json()) == (403, {"error": "Your account is awaiting admin approval"})


def test_me_needs_a_valid_token(client):
    assert client.get("/api/auth/me").json() == {"error": "Access denied"}
    res = client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert (res.status_code, res.json()) == (403, {"error": "Invalid token"})
    assert client.put("/api/auth/me", json={"name": "x"}).status_code == 401


def test_update_profile_and_password(api, client):
    headers, _ = api.approved_user()
    res = client.put("/api/auth/me", headers=headers, json={"name": " New ", "email": "New@test.com"})
    assert res.status_code == 200
    assert res.json()["user"] == {"id": 1, "name": "New", "email": "new@test.com", "isAdmin": False}
    headers = {"Authorization": f"Bearer {res.json()['token']}"}

    assert client.put("/api/auth/me", headers=headers, json={"password": "newpass"}).status_code == 200
    assert api.login("new@test.com", "newpass").status_code == 200


def test_update_profile_validation(api, client):
    headers, _ = api.approved_user()
    api.register("taken@test.com")
    for body, message in (
        ({"name": ""}, "Name cannot be empty"),
        ({"email": " "}, "Email cannot be empty"),
        ({"email": "taken@test.com"}, "Email is already in use"),
        ({"email": ADMIN.upper()}, "The admin email cannot be changed or claimed"),
        ({"password": ""}, "No fields to update"),
    ):
        res = client.put("/api/auth/me", headers=headers, json=body)
        assert (res.status_code, res.json()) == (400, {"error": message}), body
