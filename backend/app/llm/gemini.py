"""Google Gemini provider (generativelanguage REST API).

The API key is sent in the ``x-goog-api-key`` header, never in the URL, so it
cannot leak through request logging.
"""

from __future__ import annotations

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

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

_AUTH_MARKERS = ("api key not valid", "api_key_invalid", "invalid api key")


def _error_detail(response: HttpResponse) -> str | None:
    body = response.body or {}
    error = body.get("error")
    message = error.get("message") if isinstance(error, dict) else error
    if not isinstance(message, str) or not message.strip():
        return None
    return redact(message.strip())[:200]


def _split_messages(
    messages: Sequence[BaseMessage],
) -> tuple[str | None, list[dict[str, Any]]]:
    """Gemini takes system text separately and only user/model turns."""
    system_parts: list[str] = []
    contents: list[dict[str, Any]] = []
    for message in messages:
        role = message_role(message)
        text = message_text(message)
        if role == "system":
            system_parts.append(text)
            continue
        contents.append(
            {"role": "model" if role == "assistant" else "user", "parts": [{"text": text}]}
        )
    system_text = "\n\n".join(part for part in system_parts if part.strip()) or None
    return system_text, contents


class GeminiProvider(LLMProvider):
    name = "gemini"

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
            base_url=GEMINI_BASE_URL,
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
        lowered = f"{detail or ''} {response.text[:300]}".lower()
        auth_marker = any(marker in lowered for marker in _AUTH_MARKERS)

        if status in (401, 403) or auth_marker:
            raise ProviderAuthError(
                f"Gemini rejected the credentials (HTTP {status}){suffix}",
                provider=self.name,
                model=self.model,
                status_code=status,
            )
        if status == 429:
            raise ProviderRateLimited(
                f"Gemini rate limit reached (HTTP 429){suffix}",
                provider=self.name,
                model=self.model,
                status_code=status,
            )
        if status >= 500:
            raise ProviderUpstreamError(
                f"Gemini is temporarily unavailable (HTTP {status}){suffix}",
                provider=self.name,
                model=self.model,
                status_code=status,
            )
        raise ProviderUpstreamError(
            f"Gemini rejected the request (HTTP {status}){suffix}",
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
            raise ProviderNotConfigured("Gemini API key is not configured", provider=self.name)

        system_text, contents = _split_messages(messages)
        generation_config: dict[str, Any] = {"temperature": 0.1, "maxOutputTokens": 1024}
        if schema is not None:
            generation_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": generation_config,
        }
        if system_text:
            payload["systemInstruction"] = {"parts": [{"text": system_text}]}

        response = self._http.post_json(
            f"/models/{self.model}:generateContent",
            payload=payload,
            headers={
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        self._raise_for_status(response)

        body = response.body or {}
        try:
            parts = body["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderMalformedResponse(
                "Gemini returned no completion text",
                provider=self.name,
                model=self.model,
                status_code=response.status_code,
            ) from exc

        text = "".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
        if not text.strip():
            raise ProviderMalformedResponse(
                "Gemini returned an empty completion",
                provider=self.name,
                model=self.model,
                status_code=response.status_code,
            )

        usage_raw = body.get("usageMetadata")
        usage = None
        if isinstance(usage_raw, dict):
            usage = {
                "prompt_tokens": usage_raw.get("promptTokenCount"),
                "completion_tokens": usage_raw.get("candidatesTokenCount"),
                "total_tokens": usage_raw.get("totalTokenCount"),
            }
        return text, usage
