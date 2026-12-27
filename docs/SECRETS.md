# Secrets

Credentials are JSON files in `config/credentials/`, which is gitignored. There are no `.env` files and no secret environment variables. Fake versions live in `config/examples/`.

| File | Keys | Used by |
| :--- | :--- | :--- |
| `gemini.json` (required) | `api_key`, `jwt_secret` | Gemini calls; signing login tokens |
| `gmail_token.json` | `client_id`, `client_secret`, `refresh_token` | Access request emails |
| `google_oauth.json` | `web` OAuth client | `scripts/authorize_gmail.py` only |

`gemini.json` is read at startup, so restart after changing it. Changing `jwt_secret` signs everyone out. Rotating `api_key` does not, unless `jwt_secret` is changed too. Installs migrated from the old layout have both set to the same key: give `jwt_secret` its own random value when a one-time sign-out is acceptable.

## Gmail notifications

```bash
backend/.venv/bin/python scripts/authorize_gmail.py
```

This saves a send-only token. Copy `gmail_token.json` to the server. Without it registration still works and no email is sent.

## Logs

Login tokens travel in the WebSocket URL. The API has no access log and redacts `token=` and `key=` from server messages.

## Leaks

Revoke the key in Google AI Studio, replace it in `gemini.json` (and `jwt_secret` if they match), and purge it from git history.
