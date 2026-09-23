# ConfidenceReach

AI-powered LinkedIn outreach that reframes candidate insecurities into confident, evidence-backed messages. The app runs a six-agent LangGraph pipeline with free/self-hosted LLM options and BYOK support for Pro plans.

## Architecture

```
api/                 # FastAPI entrypoint and /api/v1 routes
backend/agents/      # Six agent implementations
backend/llm/         # LLM clients and provider routing
backend/workers/     # Background queue and scraping workers
graph/               # Canonical LangGraph state, nodes, edges, and runner
db/                  # Database models, initialization, and queries
core/                # Shared configuration, scraping, embeddings, and quotas
frontend/            # Streamlit pages and reusable UI components
prompts/             # Versioned per-agent system prompts
tests/               # Unit and deterministic end-to-end tests
infra/               # Docker Compose and deployment configuration
```

## Quick start

```bash
cp .env.example .env       # fill in GROQ_API_KEY (free) at minimum
pip install -r requirements.txt
make dev                   # uvicorn on :8000
make worker                # background worker (separate terminal)
make test                  # pytest
```

Poetry is also supported for reproducible local environments:

```powershell
poetry install
poetry run pytest -q
poetry run uvicorn api.main:app --reload --port 8000
```

Poetry is the canonical dependency manager. `requirements.txt` remains available as a fallback for platforms that install with pip.

## LLM strategy

| Provider | Plan | Notes |
|---|---|---|
| Groq | free | Hosted provider for cloud deployment |
| Together | free | Additional hosted fallback |
| Ollama | self-host | Local development fallback |
| BYOK | pro only | User supplies an OpenAI or Anthropic key |

The router (`backend/llm/llm_router.py`) falls through providers on failure. Use `LLM_MODE=ollama` for local-only Ollama or `LLM_MODE=auto` for hosted providers with Ollama fallback.

## Agent pipeline

1. **A1 Research** — scrape job and recruiter context
2. **A2 Profile Analyzer** — skill match and gap score
3. **A3 Confidence Coach** — reframe insecurities using evidence
4. **A4 Message Crafter** — create three message variants
5. **A5 Tone Reviewer** — score and retry weak drafts
6. **A6 Delivery** — produce clipboard-ready output

The graph is exposed through FastAPI routes under `/api/v1`. `POST /api/v1/generate` queues a run, `/api/v1/status/{session_id}` reports progress, and `POST /api/v1/run` streams model output as SSE.

## Deploy

### Backend API

The API can be deployed to Railway, Render, Fly.io, or any Docker host.

- Build: use the Dockerfile in the repository root; it installs from `poetry.lock`
- Start: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
- Required environment: `GROQ_API_KEY`, `LLM_MODE=auto`, and `ALLOWED_ORIGINS` as a JSON list, for example `["https://your-frontend.example.com"]`
- Health check: `/`

For Railway, create a service from this repository, use the Dockerfile, and set `GROQ_API_KEY` and `LLM_MODE=auto`. The container honors the platform-provided `PORT` value. Do not upload `.env`; add secrets in the hosting provider's environment settings.

### Frontend

Deploy the Streamlit UI as a second service:

```bash
streamlit run frontend/app.py --server.address 0.0.0.0 --server.port $PORT
```

The frontend service should call the deployed API URL by setting `BACKEND_URL=https://your-api.example.com`. Add that frontend URL to the API's `ALLOWED_ORIGINS` setting before production use.

### Local Docker stack

```bash
docker compose -f infra/docker-compose.yml up --build
```

The Compose file includes API, worker, PostgreSQL, and Redis services. The current API persistence layer uses SQLite by default; migrate `db/database.py` to the configured Postgres URL before relying on the PostgreSQL service for production persistence.

### Deployment order

1. Deploy the API and copy its public URL.
2. Set `BACKEND_URL` on the Streamlit service to that API URL.
3. Set the Streamlit public URL in the API's `ALLOWED_ORIGINS` JSON list.
4. Add `GROQ_API_KEY` and set `LLM_MODE=auto` on the API service.
