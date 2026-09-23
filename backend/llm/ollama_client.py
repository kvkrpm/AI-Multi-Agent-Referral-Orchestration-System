"""Local Ollama client (llama3 / mistral) for dev / self-hosted free tier."""
from __future__ import annotations
import httpx
from typing import Sequence
from .base import LLMClient, ChatMessage, ChatResponse
from ..config import get_settings


class OllamaClient(LLMClient):
    name = "ollama"

    def __init__(self, host: str | None = None, model: str | None = None):
        s = get_settings()
        self.host = (host or s.ollama_host).rstrip("/")
        self.model = model or s.ollama_model

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs,
    ) -> ChatResponse:
        payload = {
            "model": model or self.model,
            "messages": [m.to_dict() for m in messages],
            "stream": False,
            "keep_alive": "10m",
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        async with httpx.AsyncClient(timeout=300) as cx:
            r = await cx.post(f"{self.host}/api/chat", json=payload)
            r.raise_for_status()
            data = r.json()
        return ChatResponse(
            content=data["message"]["content"],
            model=data.get("model", self.model),
            provider=self.name,
            prompt_tokens=data.get("prompt_eval_count", 0),
            completion_tokens=data.get("eval_count", 0),
            raw=data,
        )

    async def health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as cx:
                r = await cx.get(f"{self.host}/api/tags")
                return r.status_code == 200
        except Exception:
            return False
