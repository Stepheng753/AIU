"""Paths and settings. Secrets come only from JSON files in config/credentials/.

The environment variables read here are non-secret location overrides used by tests
and local tooling.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

GEMINI_WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
GEMINI_REST_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
)


def config_dir() -> Path:
    return Path(os.environ.get("AIU_CONFIG_DIR") or ROOT / "config")


def data_dir() -> Path:
    return Path(os.environ.get("AIU_DATA_DIR") or ROOT / "backend" / "data")


def db_path() -> Path:
    return data_dir() / "aiu.db"


def model_config_path() -> Path:
    return config_dir() / "model_config.yaml"


def gmail_token_path() -> Path:
    return config_dir() / "credentials" / "gmail_token.json"


class Settings:
    """Loaded once at startup; restart the app to pick up changes."""

    gemini_api_key: str = ""
    jwt_secret: str = ""
    admin_email: str = ""
    public_url: str = ""

    def load(self) -> None:
        gemini = _read_json(config_dir() / "credentials" / "gemini.json")
        app = _read_json(config_dir() / "app.json")
        for name, value in (
            ("api_key", gemini.get("api_key")),
            ("jwt_secret", gemini.get("jwt_secret")),
            ("admin_email", app.get("admin_email")),
        ):
            if not isinstance(value, str) or not value:
                raise RuntimeError(f"Missing required setting '{name}' in config/")
        self.gemini_api_key = gemini["api_key"]
        self.jwt_secret = gemini["jwt_secret"]
        self.admin_email = app["admin_email"].lower()
        self.public_url = app.get("public_url", "")


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RuntimeError(f"Missing required file: {path}") from None
    except (OSError, ValueError) as err:
        # Never include the file contents in the message
        raise RuntimeError(f"Cannot read {path}: {type(err).__name__}") from None
    if not isinstance(data, dict):
        raise RuntimeError(f"{path} must contain a JSON object")
    return data


settings = Settings()
