# Backend

FastAPI app serving the REST API and the Gemini Live voice proxy. Every route starts with `/api`.

| Route | Auth | Purpose |
| :--- | :--- | :--- |
| `GET /api/health` | none | Health check |
| `POST /api/auth/register`, `POST /api/auth/login` | none | Request access, sign in |
| `GET`, `PUT /api/auth/me` | user | Read or update the profile |
| `GET`, `DELETE /api/history` | user | List or clear saved pairs |
| `POST /api/pair`, `DELETE /api/pair/{id}` | user | Save or delete a pair |
| `POST /api/transcribe` | user | Transcribe base64 `audio/mp4` |
| `GET /api/admin/users`, `PUT`, `DELETE /api/admin/users/{id}` | admin | Manage accounts |
| `WS /api/ws?token=...` | user | Voice session |
| `/api/docs`, `/api/openapi.json` | none | API reference |

Errors are always `{"error": "..."}`. JSON bodies are limited to 100 kB.

| File | Role |
| :--- | :--- |
| `app/main.py` | App, startup checks, error format |
| `app/middleware.py` | Security headers, CORS, body parsing |
| `app/security.py` | Passwords and tokens |
| `app/routes/` | HTTP endpoints |
| `app/gemini_proxy.py`, `app/prompts.py` | Voice session and interview prompts |
| `app/db.py` | Schema, migrations, queries |
| `app/mailer.py` | Gmail notifications |
| `app/logs.py` | Removes tokens and keys from logs |

`data/` (gitignored) holds `aiu.db`. Run tests with `.venv/bin/python -m pytest` from this folder, or `../scripts/system.sh --test`.

`AIU_CONFIG_DIR` and `AIU_DATA_DIR` move the config and data folders, and `AIU_CREATE_DB=1` allows creating a missing database. Tests use all three; none holds a secret.
