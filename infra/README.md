# Infrastructure

`compose.yml` (project `aiu`) runs two containers on the external `proxy` network:

- `aiu-api`: `api.Dockerfile`, uvicorn on port 3000, user `1000:1000`. Mounts `../config` read-only and `../backend/data`.
- `aiu-web`: `web.Dockerfile`, the built frontend served by nginx using `nginx.conf`.

Traefik (from the `Services` repo) sends `aiu.stepheng753.com/api` to the API and everything else to the web container. `.dockerignore` at the repo root keeps config, data and dependencies out of the build.
