"""
llm.py
Central LLM client factory for ConfidenceReach.

Primary:  ChatOllama  (local, zero-cost)
Fallback: ChatGroq    (free tier, cloud — set GROQ_API_KEY in .env)

All agents import get_llm() from here.
BaseAgent calls this in __init__ so the model is swappable via config
without touching any agent code.
"""

import logging
from langchain_ollama import ChatOllama
from core.config import settings

logger = logging.getLogger(__name__)


def get_llm(temperature: float = 0.7):
    """
    Returns a ChatOllama instance connected to the local Ollama server.
    Falls back to ChatGroq if GROQ_API_KEY is set and Ollama is unreachable.

    Args:
        temperature: Sampling temperature (0.0 = deterministic, 1.0 = creative).

    Returns:
        A LangChain chat model instance.
    """
    if _ollama_available():
        logger.debug(f"LLM: using Ollama ({settings.OLLAMA_MODEL})")
        return ChatOllama(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=temperature,
        )

    if settings.GROQ_API_KEY:
        logger.warning("Ollama unreachable — falling back to Groq.")
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=settings.GROQ_MODEL,
            api_key=settings.GROQ_API_KEY,
            temperature=temperature,
        )

    raise RuntimeError(
        "No LLM available. Start Ollama (`ollama serve`) "
        "or set GROQ_API_KEY in your .env file."
    )


def _ollama_available() -> bool:
    """Quick connectivity check against Ollama's /api/tags endpoint."""
    import httpx
    try:
        resp = httpx.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=3.0)
        return resp.status_code == 200
    except Exception:
        return False