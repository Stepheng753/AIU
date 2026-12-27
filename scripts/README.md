# Scripts

`system.sh` works from any directory. Run `system.sh --help` for the options: `--start`, `--stop`, `--restart`, `--status` (Docker), `--test`, `--dev` (local reload) and `--init-db`.

`authorize_gmail.py` is a one-time sign-in that creates `config/credentials/gmail_token.json`. It needs `config/credentials/google_oauth.json` and port 5000 free:

```bash
backend/.venv/bin/python scripts/authorize_gmail.py
```
