"""Behaviour shared by all endpoints, and startup checks."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.db import fetch_all
from app.main import app

JSON = {"Content-Type": "application/json"}


def test_health_and_docs_are_public(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/openapi.json").status_code == 200
    docs = client.get("/api/docs")
    assert docs.status_code == 200
    assert "content-security-policy" not in docs.headers


def test_head_and_trailing_slash(client):
    assert client.head("/api/health").status_code == 200
    assert client.get("/api/health/", follow_redirects=False).status_code == 200


def test_every_route_is_under_api(client):
    assert all(path.startswith("/api") for path in client.get("/api/openapi.json").json()["paths"])


def test_security_and_cors_headers(client):
    headers = client.get("/api/history").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "SAMEORIGIN"
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["access-control-allow-origin"] == "*"

    preflight = client.options("/api/pair", headers={"Access-Control-Request-Headers": "authorization"})
    assert preflight.status_code == 204
    assert preflight.headers["access-control-allow-headers"] == "authorization"


@pytest.mark.parametrize("content, status, message", [
    ("{bad", 400, "Invalid JSON body"),
    ('"a string"', 400, "Invalid JSON body"),
    ('{"a":"' + "x" * 102400 + '"}', 413, "Request body too large"),
])
def test_bad_bodies(client, content, status, message):
    res = client.post("/api/auth/login", content=content, headers=JSON)
    assert (res.status_code, res.json()) == (status, {"error": message})


def test_chunked_body_over_the_limit(client):
    res = client.post("/api/auth/login", content=iter([b"x" * 60000, b"x" * 60000]), headers=JSON)
    assert res.status_code == 413


def test_missing_json_body_matches_previous_server(client):
    res = client.post("/api/auth/login", content="email=a")
    assert (res.status_code, res.json()) == (500, {"error": "Internal server error"})


def test_unknown_routes_and_methods(client):
    for method, path in (("GET", "/api/nope"), ("PATCH", "/api/history"), ("GET", "/")):
        res = client.request(method, path)
        assert (res.status_code, res.json()) == (404, {"error": "Not found"})


def test_refuses_to_start_without_database(monkeypatch):
    monkeypatch.delenv("AIU_CREATE_DB")
    with pytest.raises(RuntimeError, match="Database not found"), TestClient(app):
        pass


def test_refuses_to_start_without_credentials(config_dir):
    (config_dir / "credentials" / "gemini.json").unlink()
    with pytest.raises(RuntimeError, match="gemini.json"), TestClient(app):
        pass


def test_old_schema_is_migrated(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    db = sqlite3.connect(data / "aiu.db")
    db.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL);
        CREATE TABLE qa_pairs (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            question TEXT NOT NULL, answer TEXT NOT NULL, timestamp DATETIME);
        INSERT INTO users (name, email, password_hash) VALUES ('Old', 'o@test.com', 'h');
    """)
    db.close()
    with TestClient(app):
        assert fetch_all("SELECT status, token_version FROM users") == [{"status": "approved", "token_version": 0}]
        assert "category" in [c["name"] for c in fetch_all("PRAGMA table_info(qa_pairs)")]
