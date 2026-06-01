"""Together AI free-tier client (Mistral-7B)."""
from __future__ import annotations
import httpx
from typing import Sequence
from .base import LLMClient, ChatMessage, ChatResponse
from ..config import get_settings


TOGETHER_URL = "https://api.together.xyz/v1/chat/completions"


class TogetherClient(LLMClient):
    name = "together"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        s = get_settings()
        self.api_key = api_key or s.together_api_key
        self.model = model or s.together_model
        if not self.api_key:
            raise ValueError("TOGETHER_API_KEY not set")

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
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=60) as cx:
            r = await cx.post(TOGETHER_URL, json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        choice = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return ChatResponse(
            content=choice,
            model=data.get("model", self.model),
            provider=self.name,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            raw=data,
        )

    async def health(self) -> bool:
        try:
            await self.chat([ChatMessage("user", "ping")], max_tokens=4)
            return True
        except Exception:
            return False
