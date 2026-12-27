# Setup Guide

## Prerequisites

Python 3.12 (with `venv`), Node.js 22 and npm. Docker only for running the containers.

## Configure

```bash
cp config/examples/gemini.json config/credentials/gemini.json
```

Set `api_key` to your Gemini API key and `jwt_secret` to a long random string. Set `admin_email` in `config/app.json`. For a brand new install, create the database:

```bash
./scripts/system.sh --init-db
```

## Run

```bash
./scripts/system.sh --dev
```

This installs dependencies if needed, starts uvicorn on port 3001 and Vite on `http://localhost:5173` (which proxies `/api`, WebSockets included), and stops both on Ctrl+C.

Gmail notifications are optional; see [SECRETS.md](SECRETS.md).

## Test

```bash
./scripts/system.sh --test
```
