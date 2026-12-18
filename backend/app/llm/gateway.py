"""Provider selection and bounded fallback.

Modes:
  mock   - deterministic, offline (default)
  groq   - Groq only, never switches provider
  gemini - Gemini only, never switches provider
  auto   - configured primary, then at most one fallback attempt

A gateway call makes at most two model attempts in total.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.llm.base import LLMProvider, LLMResponse
from app.llm.errors import LLMError, LLMErrorCategory, LLMGatewayError
from app.llm.log import log_event

VALID_MODES = {"mock", "groq", "gemini", "auto"}


class LLMGateway:
    def __init__(
        self,
        providers: Mapping[str, LLMProvider],
        *,
        mode: str = "mock",
        primary: str = "groq",
        fallback: str | None = "gemini",
    ) -> None:
        self._providers = dict(providers)
        self.mode = mode if mode in VALID_MODES else "mock"
        self.primary = primary
        self.fallback = fallback if fallback and fallback != primary else None
        self._lock = threading.Lock()
        self._last_error: dict[str, Any] | None = None

    # ---------------------------------------------------------------- planning
    def plan(self) -> list[str]:
        """Provider names in the order this gateway will try them."""
        if self.mode == "mock":
            return ["mock"]
        if self.mode in ("groq", "gemini"):
            # Explicit selection: no silent switching, even on failure.
            return [self.mode]

        configured = [
            name
            for name in (self.primary, self.fallback)
            if name and name in self._providers and self._providers[name].configured
        ]
        if not configured:
            # AUTO with no keys degrades to the offline provider, never to a crash.
            return ["mock"]

        order: list[str] = []
        if self.primary in self._providers:
            order.append(self.primary)
        if self.fallback and self.fallback in self._providers:
            order.append(self.fallback)
        return order or ["mock"]

    @property
    def selected_provider(self) -> str:
        return self.plan()[0]

    @property
    def fallback_enabled(self) -> bool:
        return len(self.plan()) > 1

    # ------------------------------------------------------------------ calling
    def generate(
        self,
        messages: Sequence[BaseMessage],
        *,
        schema: type[BaseModel] | None = None,
        max_retries: int | None = None,
    ) -> LLMResponse:
        order = self.plan()
        attempts: list[dict[str, Any]] = []

        for index, name in enumerate(order):
            provider = self._providers.get(name)
            if provider is None:  # pragma: no cover - plan() only names known providers
                continue
            try:
                response = provider.generate(
                    messages, schema=schema, max_retries=max_retries
                )
            except LLMError as exc:
                attempts.append(exc.to_dict())
                self._remember(exc)
                log_event(
                    "provider_failed",
                    level=30,
                    provider=exc.provider or name,
                    category=exc.category.value,
                    status_code=exc.status_code,
                    attempt=index + 1,
                )
                if index + 1 < len(order):
                    log_event(
                        "fallback",
                        level=30,
                        primary=name,
                        fallback=order[index + 1],
                        reason=exc.category.value,
                    )
                continue

            response.fallback_used = index > 0
            response.path = order[: index + 1]
            log_event(
                "gateway_success",
                provider=response.provider,
                model=response.model,
                fallback_used=response.fallback_used,
                latency_ms=response.latency_ms,
            )
            return response

        summary = ", ".join(
            f"{attempt['provider']}={attempt['category']}" for attempt in attempts
        )
        last_category = None
        if attempts:
            try:
                last_category = LLMErrorCategory(attempts[-1]["category"])
            except ValueError:  # pragma: no cover - defensive
                last_category = LLMErrorCategory.UPSTREAM_ERROR
        raise LLMGatewayError(
            f"No AI provider could answer ({summary or 'none configured'})",
            attempts=attempts,
            category=last_category,
        )

    # ------------------------------------------------------------------ status
    def _remember(self, exc: LLMError) -> None:
        with self._lock:
            self._last_error = {
                "category": exc.category.value,
                "provider": exc.provider,
                "at": datetime.now(timezone.utc).isoformat(),
            }

    def last_error(self) -> dict[str, Any] | None:
        with self._lock:
            return dict(self._last_error) if self._last_error else None

    def _role(self, name: str) -> str:
        if name == "mock":
            return "offline"
        if name == self.primary:
            return "primary"
        if name == self.fallback:
            return "fallback"
        return "available"

    def status(self) -> dict[str, Any]:
        plan = self.plan()
        providers: list[dict[str, Any]] = []
        for name in ("groq", "gemini", "mock"):
            provider = self._providers.get(name)
            if provider is None:
                continue
            state = provider.status().to_dict()
            state["role"] = self._role(name)
            providers.append(state)

        return {
            "mode": self.mode,
            "effective_mode": "mock" if plan == ["mock"] else self.mode,
            "primary_provider": self.primary,
            "fallback_provider": self.fallback,
            "selected_provider": plan[0],
            "fallback_enabled": len(plan) > 1,
            "providers": providers,
            "last_error": self.last_error(),
        }
