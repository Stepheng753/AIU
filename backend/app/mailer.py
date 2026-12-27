"""Send mail through the Gmail API using the token made by scripts/authorize_gmail.py."""
import base64
import json
import logging

import httpx

from .config import gmail_token_path

log = logging.getLogger("aiu")

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


def send_email(to: str, subject: str, text: str) -> None:
    path = gmail_token_path()
    if not path.is_file():
        log.warning("Email not sent: run scripts/authorize_gmail.py to set up Gmail.")
        return
    token = json.loads(path.read_text(encoding="utf-8"))

    token_response = httpx.post(TOKEN_URL, timeout=30, data={
        "client_id": token.get("client_id"),
        "client_secret": token.get("client_secret"),
        "refresh_token": token.get("refresh_token"),
        "grant_type": "refresh_token",
    })
    token_data = token_response.json()
    if not token_response.is_success:
        raise RuntimeError(f"Gmail authorization failed: {token_data.get('error')}")

    message = "\r\n".join([
        f"To: {to}",
        f"Subject: {subject}",
        "Content-Type: text/plain; charset=utf-8",
        "Content-Transfer-Encoding: base64",
        "",
        base64.b64encode(text.encode()).decode(),
    ])
    response = httpx.post(
        SEND_URL,
        timeout=30,
        headers={"Authorization": f"Bearer {token_data.get('access_token')}"},
        json={"raw": base64.urlsafe_b64encode(message.encode()).decode().rstrip("=")},
    )
    if not response.is_success:
        raise RuntimeError(f"Gmail send failed with status {response.status_code}")
