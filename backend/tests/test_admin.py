import base64
import time

import httpx

from .conftest import ADMIN


def admin_headers(api):
    api.register(ADMIN)
    return {"Authorization": f"Bearer {api.login(ADMIN).json()['token']}"}


def update(client, headers, user_id, body):
    return client.put(f"/api/admin/users/{user_id}", headers=headers, json=body)


def test_new_registrations_are_pending_until_approved(api, client):
    admin = admin_headers(api)
    user_id = api.register("user@test.com").json()["id"]
    assert api.login("user@test.com").status_code == 403

    assert update(client, admin, user_id, {"status": "approved"}).status_code == 200
    res = api.login("user@test.com")
    assert res.status_code == 200
    assert res.json()["user"]["isAdmin"] is False

    listed = client.get("/api/admin/users", headers=admin).json()
    assert [u["email"] for u in listed] == [ADMIN, "user@test.com"]
    assert "password_hash" not in listed[0]


def test_admin_is_emailed_about_a_new_request(api, config_dir, monkeypatch):
    (config_dir / "credentials" / "gmail_token.json").write_text("{}")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"access_token": "x"})

    monkeypatch.setattr(httpx, "post", fake_post)
    api.register("mail@test.com")
    deadline = time.time() + 5
    while len(calls) < 2 and time.time() < deadline:
        time.sleep(0.01)

    message = base64.urlsafe_b64decode(calls[1][1]["json"]["raw"] + "===").decode()
    assert f"To: {ADMIN}" in message
    body = base64.b64decode(message.split("\r\n\r\n")[1]).decode()
    assert "mail@test.com" in body and "http://aiu" in body
    assert calls[1][1]["headers"]["Authorization"] == "Bearer x"


def test_a_mail_failure_does_not_fail_registration(api, config_dir, monkeypatch):
    (config_dir / "credentials" / "gmail_token.json").write_text("{}")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(400, json={"error": "bad"}))
    assert api.register("mail@test.com").status_code == 201


def test_non_admins_are_blocked(api, client):
    headers, _ = api.approved_user()
    for path in ("/api/admin/users", "/api/admin/unknown"):
        res = client.get(path, headers=headers)
        assert (res.status_code, res.json()) == (403, {"error": "Admin access required"})
    assert client.get("/api/admin/unknown").status_code == 401


def test_password_reset_signs_the_user_out(api, client):
    admin = admin_headers(api)
    headers, _ = api.approved_user()
    assert update(client, admin, 2, {"password": "resetpass123"}).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 403
    assert api.login("user@test.com", "resetpass123").status_code == 200


def test_resetting_own_password_keeps_the_admin_signed_in(api, client):
    admin = admin_headers(api)
    assert update(client, admin, 1, {"password": "another"}).status_code == 200
    assert client.get("/api/auth/me", headers=admin).status_code == 200


def test_deactivation_applies_immediately(api, client):
    admin = admin_headers(api)
    headers, _ = api.approved_user()
    assert update(client, admin, 2, {"status": "deactivated"}).status_code == 200
    assert client.get("/api/history", headers=headers).status_code == 403
    assert api.login("user@test.com").json() == {"error": "Your account has been deactivated"}


def test_update_validation(api, client):
    admin = admin_headers(api)
    api.register("user@test.com")
    for user_id, body, status, message in (
        (999, {}, 404, "User not found"),
        (2, {}, 400, "No fields to update"),
        (2, {"status": "boss"}, 400, "Invalid status"),
        (1, {"status": "deactivated"}, 400, "The admin account cannot be deactivated"),
    ):
        res = update(client, admin, user_id, body)
        assert (res.status_code, res.json()) == (status, {"error": message})


def test_rejecting_a_pending_request_deletes_it(api, client):
    admin = admin_headers(api)
    user_id = api.register("nope@test.com").json()["id"]
    assert client.delete(f"/api/admin/users/{user_id}", headers=admin).json() == {"success": True}
    assert api.login("nope@test.com").status_code == 400
    res = client.delete("/api/admin/users/1", headers=admin)
    assert (res.status_code, res.json()) == (404, {"error": "Pending request not found"})
