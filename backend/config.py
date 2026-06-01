"""Central config: env vars + LLM mode switch."""
from __future__ import annotations
import os
from dataclasses import dataclass
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    # App
    app_env: str = os.getenv("APP_ENV", "dev")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    # LLM mode: "free" | "byok" | "auto"
    llm_mode: str = os.getenv("LLM_MODE", "auto")

    # Free-tier providers
    groq_api_key: str | None = os.getenv("GROQ_API_KEY")
    groq_model: str = os.getenv("GROQ_MODEL", "llama3-70b-8192")

    together_api_key: str | None = os.getenv("TOGETHER_API_KEY")
    together_model: str = os.getenv("TOGETHER_MODEL", "mistralai/Mistral-7B-Instruct-v0.2")

    ollama_host: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3")

    # External
    serpapi_key: str | None = os.getenv("SERPAPI_KEY")

    # Infra
    database_url: str = os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/confidencereach")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    supabase_url: str | None = os.getenv("SUPABASE_URL")
    supabase_key: str | None = os.getenv("SUPABASE_KEY")

    # Auth
    clerk_jwks_url: str | None = os.getenv("CLERK_JWKS_URL")
    clerk_issuer: str | None = os.getenv("CLERK_ISSUER")

    # Billing
    stripe_secret_key: str | None = os.getenv("STRIPE_SECRET_KEY")
    stripe_webhook_secret: str | None = os.getenv("STRIPE_WEBHOOK_SECRET")


@lru_cache
def get_settings() -> Settings:
    return Settings()
