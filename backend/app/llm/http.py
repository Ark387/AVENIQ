"""Small HTTP layer shared by hosted providers.

Using httpx directly (rather than an SDK) keeps timeouts, redirects and retry
behaviour explicit and lets tests exercise real request/response handling with
``httpx.MockTransport``. Provider payloads stay in the provider modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Any

import httpx

from app.llm.errors import ProviderNetworkError, ProviderTimeout


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    body: dict[str, Any] | None
    text: str
    latency_ms: int

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


class JsonHttpClient:
    def __init__(
        self,
        *,
        provider_name: str,
        base_url: str,
        timeout_seconds: float,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.provider_name = provider_name
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def post_json(
        self,
        path: str,
        *,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> HttpResponse:
        url = f"{self.base_url}{path}"
        started = perf_counter()
        try:
            # A client per call: no hidden retries, no shared mutable state.
            with httpx.Client(
                timeout=httpx.Timeout(self.timeout_seconds),
                transport=self.transport,
                follow_redirects=False,
            ) as client:
                response = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(
                f"{self.provider_name} did not respond within {self.timeout_seconds:g}s",
                provider=self.provider_name,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderNetworkError(
                f"Could not reach {self.provider_name}",
                provider=self.provider_name,
            ) from exc

        latency_ms = int((perf_counter() - started) * 1000)
        try:
            body = response.json()
        except ValueError:
            body = None

        return HttpResponse(
            status_code=response.status_code,
            body=body if isinstance(body, dict) else None,
            text=response.text,
            latency_ms=latency_ms,
        )
