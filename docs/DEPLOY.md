# Deploying aiu.stepheng753.com

Two containers (`infra/compose.yml`): `aiu-web` (built frontend) and `aiu-api` (FastAPI, `/api` and `/api/ws`). Traefik, from the `Services` repo, handles HTTPS and routing.

On the server, in `/home/flash-server/Development/AIU`:

- `config/credentials/gemini.json` (required), `gmail_token.json`, `google_oauth.json`
- `backend/data/aiu.db`, in a folder writable by user 1000

Deploy by hand with `./scripts/system.sh --start`. A push to `main` does the same after the tests pass.

## One-time migration from the Express layout

Run these on the server. The old containers keep serving until step 2. If the branch was already merged, the automatic deploy stops before touching them because the new files are missing, and these steps still apply.

1. Check the old secrets file for an admin override. If `.env` sets `ADMIN_EMAIL` to something other than the value in `config/app.json`, change `app.json` in git first.
   ```bash
   cd /home/flash-server/Development/AIU
   grep -c '^ADMIN_EMAIL=' .env
   ```
2. Stop the old containers so the database is not being written, then update the checkout. `git checkout` drops a local mode change that would block the pull.
   ```bash
   docker compose -p aiu down
   git checkout -- scripts/deploy_prod.sh
   git checkout -q main && git pull --ff-only origin main
   ```
3. Move the data and credentials.
   ```bash
   mkdir -p backend/data config/credentials
   cp -p aiu-backend/aiu.db* backend/data/
   cp -p aiu-backend/keys/*.json config/credentials/
   (umask 077; python3 - <<'PY'
   import json
   env = dict(l.strip().split('=', 1) for l in open('.env') if '=' in l and not l.startswith('#'))
   key = env['GEMINI_API_KEY'].strip().strip('"\'')
   assert key, 'GEMINI_API_KEY is empty'
   json.dump({'api_key': key, 'jwt_secret': key}, open('config/credentials/gemini.json', 'w'))
   PY
   )
   ```
   `jwt_secret` starts as the Gemini key so existing logins stay valid.
4. Check that user 1000 owns `backend/data` and can read `config/credentials` (`ls -ln`), then start.
   ```bash
   ./scripts/system.sh --start
   curl -s https://aiu.stepheng753.com/api/health
   ```
5. After signing in and running a voice session successfully, delete `.env` and `aiu-backend/`. Keep a backup of the database first.

Browsers with the old page open must reload, since the voice socket moved from `/ws` to `/api/ws`.
