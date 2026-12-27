# Workflows

`deploy.yml` runs on a push to `main` or by hand. The `test` job runs the frontend tests and build and the backend pytest. Only if it passes does `deploy` connect over Tailscale and SSH, pull, and run `./scripts/system.sh --start`.

Secrets: `TS_OAUTH_CLIENT_ID`, `TS_OAUTH_SECRET`, `SERVER_IP`, `SSH_PRIVATE_KEY`.
