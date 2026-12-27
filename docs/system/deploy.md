# Deploying AIU.stepheng753.com

Two containers (`compose.yml`): `web` (built frontend) and `api` (Express, `/api` and `/ws`).
Traefik, from the `Services` repo, handles HTTPS and routing.

On the server, in `~/Development/AIU`:

- `.env` holds `GEMINI_API_KEY=...` (not in git)
- `aiu-backend/aiu.db` and `aiu-backend/keys/` hold the data

Deploy by hand:

```bash
docker compose up -d --build --wait
```

Pushing to `main` does the same through `.github/workflows/deploy.yaml`.
Secrets: `TS_OAUTH_CLIENT_ID`, `TS_OAUTH_SECRET`, `SERVER_IP`, `SSH_PRIVATE_KEY`.
