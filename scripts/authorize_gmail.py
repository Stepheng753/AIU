#!/usr/bin/env python3
"""One-time setup: backend/.venv/bin/python scripts/authorize_gmail.py

Signs in to Google and saves a send-only Gmail token to config/credentials/gmail_token.json.
"""
import json
import os
import secrets
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import httpx  # noqa: E402

from app.config import config_dir, gmail_token_path, settings  # noqa: E402
from app.mailer import send_email  # noqa: E402

# Must match a redirect URI registered on the OAuth client
PORT = 5000
REDIRECT_URI = f"http://localhost:{PORT}/login_oauth"


def main() -> int:
    settings.load()
    client = json.loads((config_dir() / "credentials" / "google_oauth.json").read_text())["web"]
    state = secrets.token_hex(16)
    result = {}

    auth_url = f"{client['auth_uri']}?" + urlencode({
        "client_id": client["client_id"],
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/gmail.send",
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    })

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):  # the request line contains the authorization code
            pass

        def reply(self, status: int, text: str):
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(text.encode())

        def do_GET(self):
            query = parse_qs(urlsplit(self.path).query)
            code = query.get("code", [""])[0]
            if not code or query.get("state", [""])[0] != state:
                return self.reply(400, "Invalid request")
            try:
                data = httpx.post(client["token_uri"], timeout=30, data={
                    "code": code,
                    "client_id": client["client_id"],
                    "client_secret": client["client_secret"],
                    "redirect_uri": REDIRECT_URI,
                    "grant_type": "authorization_code",
                }).json()
                if not data.get("refresh_token"):
                    raise RuntimeError(data.get("error") or "No refresh token returned")

                descriptor = os.open(gmail_token_path(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(descriptor, "w") as token_file:
                    json.dump({
                        "client_id": client["client_id"],
                        "client_secret": client["client_secret"],
                        "refresh_token": data["refresh_token"],
                    }, token_file)
                send_email(settings.admin_email, "AIU email is set up",
                           "You will be emailed when someone requests access.")
                self.reply(200, "Done. Check your inbox, then close this tab.")
                print("Saved config/credentials/gmail_token.json and sent a test email.")
                result["code"] = 0
            except Exception as err:
                self.reply(500, "Authorization failed, see the terminal.")
                print(f"Authorization failed: {err}", file=sys.stderr)
                result["code"] = 1

    with HTTPServer(("localhost", PORT), Callback) as server:
        print(f"Open this URL and sign in:\n\n{auth_url}\n")
        while "code" not in result:
            server.handle_request()
    return result["code"]


if __name__ == "__main__":
    sys.exit(main())
