"""Groq provider (OpenAI-compatible chat completions)."""

from __future__ import annotations

import time
from typing import Any, Sequence

import httpx
from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.llm.base import LLMProvider, message_role, message_text
from app.llm.errors import (
    ProviderAuthError,
    ProviderMalformedResponse,
    ProviderNotConfigured,
    ProviderRateLimited,
    ProviderUpstreamError,
)
from app.llm.http import HttpResponse, JsonHttpClient
from app.llm.log import redact

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


def _usage(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    return {
        "prompt_tokens": raw.get("prompt_tokens"),
        "completion_tokens": raw.get("completion_tokens"),
        "total_tokens": raw.get("total_tokens"),
    }


def _error_detail(response: HttpResponse) -> str | None:
    body = response.body or {}
    error = body.get("error")
    message = error.get("message") if isinstance(error, dict) else error
    if not isinstance(message, str) or not message.strip():
        return None
    return redact(message.strip())[:200]


class GroqProvider(LLMProvider):
    name = "groq"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        super().__init__(model=model, timeout_seconds=timeout_seconds)
        self._api_key = (api_key or "").strip()
        self._http = JsonHttpClient(
            provider_name=self.name,
            base_url=GROQ_BASE_URL,
            timeout_seconds=timeout_seconds,
            transport=transport,
        )

    @property
    def configured(self) -> bool:
        return bool(self._api_key)

    def _raise_for_status(self, response: HttpResponse) -> None:
        if response.ok:
            return
        detail = _error_detail(response)
        suffix = f": {detail}" if detail else ""
        status = response.status_code

        if status in (401, 403):
            raise ProviderAuthError(
                f"Groq rejected the credentials (HTTP {status}){suffix}",
                provider=self.name,
                model=self.model,
                status_code=status,
            )
        if status == 429:
            raise ProviderRateLimited(
                f"Groq rate limit reached (HTTP 429){suffix}",
                provider=self.name,
                model=self.model,
                status_code=status,
            )
        if status >= 500:
            raise ProviderUpstreamError(
                f"Groq is temporarily unavailable (HTTP {status}){suffix}",
                provider=self.name,
                model=self.model,
                status_code=status,
            )
        raise ProviderUpstreamError(
            f"Groq rejected the request (HTTP {status}){suffix}",
            provider=self.name,
            model=self.model,
            status_code=status,
        )

    def _complete(
        self,
        messages: Sequence[BaseMessage],
        *,
        schema: type[BaseModel] | None,
    ) -> tuple[str, dict[str, Any] | None]:
        if not self.configured:
            raise ProviderNotConfigured("Groq API key is not configured", provider=self.name)

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.1,
            "max_tokens": 1024,
            "messages": [
                {"role": message_role(message), "content": message_text(message)}
                for message in messages
            ],
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = self._http.post_json("/chat/completions", payload=payload, headers=headers)
        # Free tiers allow only a few requests per minute. Two short, bounded
        # waits turn a burst of chat turns into a slower success instead of a
        # failed answer. The wait stays under the request timeout budget.
        for wait_seconds in (3.0, 6.0):
            if response.status_code != 429:
                break
            time.sleep(wait_seconds)
            response = self._http.post_json("/chat/completions", payload=payload, headers=headers)
        self._raise_for_status(response)

        body = response.body or {}
        try:
            choices = body["choices"]
            content = choices[0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderMalformedResponse(
                "Groq returned no completion text",
                provider=self.name,
                model=self.model,
                status_code=response.status_code,
            ) from exc

        if not isinstance(content, str) or not content.strip():
            raise ProviderMalformedResponse(
                "Groq returned an empty completion",
                provider=self.name,
                model=self.model,
                status_code=response.status_code,
            )

        return content, _usage(body.get("usage"))
