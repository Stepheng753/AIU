#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
PYTHON="$BACKEND/.venv/bin/python"

usage() {
  cat <<'USAGE'
Usage: scripts/system.sh <option>
  --start     Build and start the containers, waiting until healthy
  --stop      Stop and remove the containers
  --restart   --stop, then --start
  --status    Show container status
  --test      Frontend tests and build, then backend tests
  --dev       Run uvicorn (port 3001) and Vite (port 5173) locally with reload
  --init-db   Create an empty database (new installs only)
  --help      Show this help
USAGE
}

compose() {
  docker compose -f "$ROOT/infra/compose.yml" "$@"
}

require_files() {
  local file missing=0
  for file in config/credentials/gemini.json backend/data/aiu.db; do
    if [[ ! -f "$ROOT/$file" ]]; then
      echo "Missing $file (see docs/DEPLOY.md)" >&2
      missing=1
    fi
  done
  if [[ $missing -ne 0 ]]; then
    exit 1
  fi
}

backend_deps() {
  if [[ ! -x "$PYTHON" ]]; then
    python3 -m venv "$BACKEND/.venv"
  fi
  "$PYTHON" -m pip install -q -r "$BACKEND/requirements-dev.txt"
}

frontend_deps() {
  if [[ ! -d "$FRONTEND/node_modules" ]]; then
    (cd "$FRONTEND" && npm ci)
  fi
}

start() {
  require_files
  compose up -d --build --wait
}

run_tests() {
  frontend_deps
  (cd "$FRONTEND" && npm test && npm run build)
  backend_deps
  (cd "$BACKEND" && "$PYTHON" -m pytest -q)
}

dev() {
  require_files
  backend_deps
  frontend_deps

  local pids=()
  # Only the processes started here are stopped
  trap 'kill "${pids[@]}" 2>/dev/null || true; wait || true' EXIT
  trap 'exit 0' INT TERM

  (cd "$BACKEND" && exec "$PYTHON" -m uvicorn app.main:app --port 3001 --reload --no-access-log) &
  pids+=($!)
  (cd "$FRONTEND" && exec node node_modules/vite/bin/vite.js --port 5173) &
  pids+=($!)

  echo "Frontend: http://localhost:5173  (Ctrl+C stops both)"
  wait -n
}

case "${1:---help}" in
  --start) start ;;
  --stop) compose down ;;
  --restart) compose down; start ;;
  --status) compose ps ;;
  --test) run_tests ;;
  --dev) dev ;;
  --init-db) backend_deps; (cd "$BACKEND" && "$PYTHON" -m app.db) ;;
  --help | -h) usage ;;
  *) usage >&2; exit 2 ;;
esac
