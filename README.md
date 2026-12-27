<div align="center">

<img src="frontend/public/logo.svg" alt="AIU" width="120" />

# AIU
**Personal Knowledge & Voice Preservation AI**

[![Status](https://img.shields.io/badge/Status-Active-success?style=for-the-badge)](/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Gemini](https://img.shields.io/badge/Gemini_Live_API-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)

*AIU interviews people by voice to preserve their knowledge, stories and expertise for a personalized AI model.*

---

</div>

## Table of Contents

- [Core Identity & Architecture](#core-identity--architecture)
- [Technology Stack](#technology-stack)
- [Repository Structure](#repository-structure)
- [Voice Interviews](#voice-interviews)
- [Accounts & Approval](#accounts--approval)
- [Testing](#testing)
- [Project Documentation](#project-documentation)
- [Configuration & Secrets](#configuration--secrets)
- [Local Development](#local-development)
- [CI/CD](#cicd)

---

## Core Identity & Architecture

Whether it is a parent passing down life lessons or an expert archiving what they know, AIU is the conversational bridge. It interviews over the Gemini Live API and stores question and answer pairs per user.

```
                Browser  https://aiu.stepheng753.com
                                  |
                               Traefik
                 /api/*  |                 |  everything else
                         v                 v
              [aiu-api  :3000]        [aiu-web  :80]
              FastAPI + uvicorn       nginx + built React app
                |          |
                |          +--- wss ---> Gemini Live   (/api/ws)
                |          +--- https -> Gemini REST, Gmail API
                v
        backend/data/aiu.db
```

## Technology Stack

| Layer | Tools |
| :--- | :--- |
| Frontend | React 19, TypeScript, Vite, Web Audio |
| Backend | Python 3.12, FastAPI, uvicorn, websockets, SQLite, PyJWT, bcrypt |
| Delivery | Docker Compose, Traefik, GitHub Actions over Tailscale |

## Repository Structure

| Path | Contents |
| :--- | :--- |
| [`frontend/`](frontend/README.md) | React web app |
| [`backend/`](backend/README.md) | FastAPI API and voice proxy; `data/` holds the database |
| [`config/`](config/README.md) | App settings, interview prompts, credentials (gitignored) |
| [`infra/`](infra/README.md) | Compose file, Dockerfiles, nginx config |
| [`scripts/`](scripts/README.md) | `system.sh` and the Gmail authorization script |
| [`docs/`](docs/README.md) | Architecture, protocol, schema, setup, deployment, test plans |
| [`.github/workflows/`](.github/workflows/README.md) | Test and deploy workflow |

## Voice Interviews

Four tracks (career, life advice, family, health), each with its own voice and roadmap, defined in [`config/model_config.yaml`](config/model_config.yaml). The file is re-read for every connection, so prompt changes need no restart. Returning users are greeted with what AIU already knows about them, and a paused session resumes on the last question. Audio is streamed as 16 kHz PCM up and 24 kHz PCM down.

## Accounts & Approval

New accounts are `pending` until the admin (the `admin_email` in `config/app.json`) approves them; the admin is emailed about each request. Deactivating an account or resetting its password takes effect immediately.

## Testing

```bash
./scripts/system.sh --test
```

Runs Vitest and the frontend build, then pytest against temporary databases with external services faked. No credentials are needed.

## Project Documentation

- [Setup](docs/SETUP.md)
- [Deployment](docs/DEPLOY.md)
- [Secrets](docs/SECRETS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [WebSocket protocol](docs/BFF_WEBSOCKET.md)
- [Database schema](docs/DATABASE_SCHEMA.md)
- Test plans: [manual](docs/testing/manual/), [agent](docs/testing/agent/)
- Agent skills: [audio](.agents/skills/audio_processing/SKILL.md), [WebSocket debugging](.agents/skills/websocket_debugging/SKILL.md), [database](.agents/skills/database_management/SKILL.md), [E2E testing](.agents/skills/agent_test/SKILL.md)

API reference while the server runs: `/api/docs`.

## Configuration & Secrets

There are no `.env` files. Credentials are JSON files in `config/credentials/` (never committed); see `config/examples/` and [Secrets](docs/SECRETS.md). The API refuses to start without `gemini.json` or the database.

## Local Development

```bash
cp config/examples/gemini.json config/credentials/gemini.json   # then fill it in
./scripts/system.sh --init-db                                   # new installs only
./scripts/system.sh --dev                                       # http://localhost:5173
```

## CI/CD

A push to `main` runs the tests and, if they pass, deploys to the server with `./scripts/system.sh --start`. See [Deployment](docs/DEPLOY.md).
