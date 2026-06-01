# ConfidenceReach — Backend (Python)

AI-powered LinkedIn outreach that reframes candidate insecurities into confident, evidence-backed messages. Six-agent pipeline orchestrated over a free-LLM router (Groq → Together → Ollama) with BYOK fallback for Pro plans.

## Architecture

```
backend/
├── agents/          # 6 agents + orchestrator (A1 research → A6 delivery)
├── llm/             # LLM router + Groq/Together/Ollama/BYOK clients
├── api/             # FastAPI app: /run, /billing, /subscription, /feedback, /usage, /auth
├── core/            # scraper, quota, usage_tracker
├── db/              # SQLAlchemy async models (User, Plan, Subscription, UsageLog…)
├── workers/         # RQ queue + Playwright LinkedIn scraper
└── config.py        # env vars + LLM mode switch

prompts/             # versioned per-agent system prompts
tests/               # unit + e2e (mocked LLM)
infra/               # docker-compose, deploy configs
```

## Quick start

```bash
cp .env.example .env       # fill in GROQ_API_KEY (free) at minimum
pip install -r requirements.txt
make dev                   # uvicorn on :8000
make worker                # background RQ worker (separate terminal)
make test                  # pytest
```

## LLM strategy (zero cost)

| Provider     | Plan       | Notes                                    |
|--------------|------------|------------------------------------------|
| Groq         | free       | llama3-70b-8192 — 6k tok/min, best free |
| Together     | free       | Mistral-7B — $25 signup credit          |
| Ollama       | self-host  | dev-only fallback                        |
| BYOK         | pro only   | user supplies OpenAI/Anthropic key      |

The router (`backend/llm/llm_router.py`) automatically falls through providers on failure.

## Agent pipeline

1. **A1 Research** — scrape JD + HR profile
2. **A2 Profile Analyzer** — skill match + gap score (JSON)
3. **A3 Confidence Coach** ⭐ — reframe insecurities (the moat)
4. **A4 Message Crafter** — 3 message variants, different tones
5. **A5 Tone Reviewer** — score + auto-loop up to 4× to fix
6. **A6 Delivery** — clipboard-ready output + LinkedIn deep-link

Stream progress via `POST /run/stream` (SSE).

## Deploy

- Backend: Railway (`railway up` from this dir)
- DB: Supabase Postgres (set `DATABASE_URL`)
- Workers: same Railway service or separate `rq worker` process
