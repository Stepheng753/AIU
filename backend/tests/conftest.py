"""Temporary config and database for every test; no real credentials or network."""
import json
import shutil
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db import execute
from app.main import app

ADMIN = "admin@test.com"
SECRET = "test-secret-key-that-is-long-enough-for-hs256"
MODEL_CONFIG = Path(__file__).resolve().parents[2] / "config" / "model_config.yaml"


@pytest.fixture
def config_dir(tmp_path):
    directory = tmp_path / "config"
    (directory / "credentials").mkdir(parents=True)
    (directory / "credentials" / "gemini.json").write_text(
        json.dumps({"api_key": "fake-gemini-key", "jwt_secret": SECRET})
    )
    (directory / "app.json").write_text(json.dumps({"admin_email": ADMIN, "public_url": "http://aiu"}))
    shutil.copy(MODEL_CONFIG, directory / "model_config.yaml")
    return directory


@pytest.fixture(autouse=True)
def environment(monkeypatch, tmp_path, config_dir):
    monkeypatch.setenv("AIU_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("AIU_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AIU_CREATE_DB", "1")

    def no_network(*args, **kwargs):
        raise AssertionError("a test tried to reach an external service")

    # TestClient does not use these module-level helpers
    monkeypatch.setattr(httpx, "post", no_network)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


class Api:
    def __init__(self, client):
        self.client = client

    def register(self, email, password="password123", name="Tester"):
        return self.client.post(
            "/api/auth/register", json={"name": name, "email": email, "password": password}
        )

    def login(self, email, password="password123"):
        return self.client.post("/api/auth/login", json={"email": email, "password": password})

    def approved_user(self, email="user@test.com", name="Tester"):
        """Register, approve and log in; return the Authorization headers and token."""
        self.register(email, name=name)
        execute("UPDATE users SET status = 'approved' WHERE email = ?", (email,))
        token = self.login(email).json()["token"]
        return {"Authorization": f"Bearer {token}"}, token


@pytest.fixture
def api(client):
    return Api(client)
