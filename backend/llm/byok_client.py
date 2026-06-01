"""BYOK (Bring Your Own Key) — paid users supply OpenAI / Anthropic key."""
from __future__ import annotations
import httpx
from typing import Sequence, Literal
from .base import LLMClient, ChatMessage, ChatResponse


Provider = Literal["openai", "anthropic"]


class BYOKClient(LLMClient):
    name = "byok"

    def __init__(self, provider: Provider, api_key: str, model: str | None = None):
        if not api_key:
            raise ValueError("BYOK api_key required")
        self.provider = provider
        self.api_key = api_key
        self.model = model or ("gpt-4o-mini" if provider == "openai" else "claude-3-5-sonnet-20241022")

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs,
    ) -> ChatResponse:
        if self.provider == "openai":
            return await self._openai(messages, model, temperature, max_tokens)
        return await self._anthropic(messages, model, temperature, max_tokens)

    async def _openai(self, messages, model, temperature, max_tokens) -> ChatResponse:
        payload = {
            "model": model or self.model,
            "messages": [m.to_dict() for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=90) as cx:
            r = await cx.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        usage = data.get("usage", {})
        return ChatResponse(
            content=data["choices"][0]["message"]["content"],
            model=data.get("model", self.model),
            provider="openai",
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            raw=data,
        )

    async def _anthropic(self, messages, model, temperature, max_tokens) -> ChatResponse:
        # Anthropic separates system from messages
        sys_msg = next((m.content for m in messages if m.role == "system"), "")
        convo = [m.to_dict() for m in messages if m.role != "system"]
        payload = {
            "model": model or self.model,
            "system": sys_msg,
            "messages": convo,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        async with httpx.AsyncClient(timeout=90) as cx:
            r = await cx.post("https://api.anthropic.com/v1/messages", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        text = "".join(b.get("text", "") for b in data.get("content", []))
        usage = data.get("usage", {})
        return ChatResponse(
            content=text,
            model=data.get("model", self.model),
            provider="anthropic",
            prompt_tokens=usage.get("input_tokens", 0),
            completion_tokens=usage.get("output_tokens", 0),
            raw=data,
        )

    async def health(self) -> bool:
        try:
            await self.chat([ChatMessage("user", "ping")], max_tokens=4)
            return True
        except Exception:
            return False
