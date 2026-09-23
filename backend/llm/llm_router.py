"""Routes a chat request to the cheapest viable LLM based on user plan.

Strategy:
  - free plan  -> Groq -> Together -> Ollama (in that order, fall through on failure)
  - pro plan   -> BYOK (if user supplied key) -> Groq fallback
  - dev / self-host -> Ollama only
"""
from __future__ import annotations
import logging
from dataclasses import dataclass
from typing import Sequence

from .base import LLMClient, ChatMessage, ChatResponse
from .groq_client import GroqClient
from .together_client import TogetherClient
from .ollama_client import OllamaClient
from .byok_client import BYOKClient
from ..config import get_settings

log = logging.getLogger(__name__)


@dataclass
class UserContext:
    user_id: str
    plan: str = "free"  # "free" | "starter" | "pro"
    byok_provider: str | None = None  # "openai" | "anthropic"
    byok_key: str | None = None


class LLMRouter:
    def __init__(self):
        self._cache: dict[str, LLMClient] = {}

    def _client(self, name: str) -> LLMClient | None:
        if name in self._cache:
            return self._cache[name]
        try:
            if name == "groq":
                c = GroqClient()
            elif name == "together":
                c = TogetherClient()
            elif name == "ollama":
                c = OllamaClient()
            else:
                return None
            self._cache[name] = c
            return c
        except Exception as e:
            log.warning("Could not init %s: %s", name, e)
            return None

    def _chain_for(self, ctx: UserContext) -> list[LLMClient]:
        s = get_settings()
        chain: list[LLMClient] = []

        if ctx.plan in ("pro", "starter") and ctx.byok_key and ctx.byok_provider:
            try:
                chain.append(BYOKClient(ctx.byok_provider, ctx.byok_key))  # type: ignore[arg-type]
            except Exception as e:
                log.warning("BYOK init failed: %s", e)

        if s.llm_mode == "ollama":
            order = ["ollama"]
        else:
            order = ["groq", "together", "ollama"]

        for name in order:
            c = self._client(name)
            if c:
                chain.append(c)
        return chain

    async def chat(
        self,
        ctx: UserContext,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> ChatResponse:
        chain = self._chain_for(ctx)
        if not chain:
            raise RuntimeError("No LLM provider available — check env keys.")

        last_err: Exception | None = None
        for client in chain:
            try:
                log.info("Trying provider=%s for user=%s", client.name, ctx.user_id)
                return await client.chat(messages, temperature=temperature, max_tokens=max_tokens)
            except Exception as e:
                last_err = e
                log.warning("Provider %s failed: %r", client.name, e)
                continue
            raise RuntimeError(f"All LLM providers failed. Last error: {last_err!r}")


_router: LLMRouter | None = None


def get_router() -> LLMRouter:
    global _router
    if _router is None:
        _router = LLMRouter()
    return _router
