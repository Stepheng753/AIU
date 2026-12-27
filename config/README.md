# Config

| Path | In git | Purpose |
| :--- | :--- | :--- |
| `app.json` | yes | `admin_email`, and `public_url` used in emails |
| `model_config.yaml` | yes | Gemini model, voices and interview prompts, re-read per connection |
| `examples/` | yes | Fake versions of every credential file |
| `credentials/` | no | `gemini.json` (required), `gmail_token.json`, `google_oauth.json` |

See [docs/SECRETS.md](../docs/SECRETS.md).
