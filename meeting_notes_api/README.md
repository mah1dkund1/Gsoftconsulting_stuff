# Meeting notes to tasks API

[![Meeting notes CI](https://github.com/mahidAtGsoft/Work/actions/workflows/meeting-notes-ci.yml/badge.svg)](https://github.com/mahidAtGsoft/Work/actions/workflows/meeting-notes-ci.yml)

`POST /extract` takes free-text meeting notes and returns the tasks in them as JSON.

```json
{"notes": "ok so ahmar you take the login bug, needs to be done by friday. and sara can you do the docs whenever you're free"}
```

```json
{"tasks": [
  {"title": "Fix login bug", "assignee": "Ahmar", "due": "Friday"},
  {"title": "Write docs", "assignee": "Sara", "due": null}
]}
```

## Run it

All commands are run inside `meeting_notes_api/` (PowerShell).

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
copy .env.example .env      # then add GEMINI_API_KEY, or set LLM_PROVIDER=ollama
.venv\Scripts\uvicorn app.main:create_app --factory --port 8001
```

Open http://127.0.0.1:8001/docs to try it. With Docker: `docker compose up --build`.

For a local model, install [Ollama](https://ollama.com), run `ollama pull llama3.2:3b` and set `LLM_PROVIDER=ollama`.

Settings are listed in [.env.example](.env.example).

## Web page

A small React page (`frontend/`): paste notes, see the tasks in a table. Build it once and the API serves it
at http://127.0.0.1:8001/.

```powershell
cd frontend
npm ci
npm run build
```

`docker compose up --build` does this for you. While changing the page, run `npm run dev` with the API running and
open http://localhost:5174. Its tests: `npm test`.

## Test

```powershell
.venv\Scripts\ruff check .
.venv\Scripts\python -m pytest --cov=app
```

The model is faked in every test, so no key, network or quota is needed.

## How a request is handled

1. `routers/extract.py` checks the request (notes of 1 to 20,000 characters).
2. `services/extraction_service.py` builds the prompt and calls the model through `llm/`.
3. The reply must match the schema in `schemas.py` exactly. If it does not, the model is told what was wrong and asked again, at most twice.
4. Rate limits, 5xx errors, timeouts and network failures are retried with growing waits.
5. Every call writes one JSON log line with tokens, cost and latency. Meeting content is not logged.

## Errors

| Status | `error` | Meaning |
|---|---|---|
| 422 | (FastAPI's format) | The request is not valid |
| 502 | `invalid_model_output` | Still not valid after the retries |
| 502 | `provider_error` | The provider refused the request or blocked the reply |
| 503 | `rate_limited` | The provider's limit was reached |
| 504 | `provider_timeout` | No answer in time |

## Limits

- A valid reply can still be wrong: validation checks the shape, not the meaning. In a first try with `llama3.2:3b`,
  "someone needs to renew the SSL certificate before March 3. Bilal will email the client." gave Bilal the certificate
  and lost the email task.
- There is no authentication or rate limit of its own, so do not expose it publicly: every request spends model quota.
- On Gemini's free tier Google may use the content to improve its products. Use made-up notes.

Design reasons are in [DECISIONS.md](DECISIONS.md).
