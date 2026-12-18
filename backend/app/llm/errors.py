"""Provider-independent error taxonomy.

Every failure mode the gateway needs to reason about has its own category, so
fallback decisions and status reporting never depend on parsing provider
messages or exception names.
"""

from __future__ import annotations

import enum
from typing import Any


class LLMErrorCategory(str, enum.Enum):
    NOT_CONFIGURED = "not_configured"
    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    NETWORK = "network"
    MALFORMED_RESPONSE = "malformed_response"
    UPSTREAM_ERROR = "upstream_error"


class LLMError(Exception):
    """Base class for all LLM failures. Messages never contain secrets."""

    category: LLMErrorCategory = LLMErrorCategory.UPSTREAM_ERROR
    retryable: bool = False

    def __init__(
        self,
        message: str,
        *,
        provider: str | None = None,
        model: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.model = model
        self.status_code = status_code

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category.value,
            "provider": self.provider,
            "model": self.model,
            "status_code": self.status_code,
            "message": self.message,
        }


class ProviderNotConfigured(LLMError):
    category = LLMErrorCategory.NOT_CONFIGURED


class ProviderAuthError(LLMError):
    category = LLMErrorCategory.AUTHENTICATION


class ProviderRateLimited(LLMError):
    category = LLMErrorCategory.RATE_LIMIT
    retryable = True


class ProviderTimeout(LLMError):
    category = LLMErrorCategory.TIMEOUT
    retryable = True


class ProviderNetworkError(LLMError):
    category = LLMErrorCategory.NETWORK
    retryable = True


class ProviderMalformedResponse(LLMError):
    category = LLMErrorCategory.MALFORMED_RESPONSE


class ProviderUpstreamError(LLMError):
    category = LLMErrorCategory.UPSTREAM_ERROR


class StructuredOutputError(LLMError):
    """The model replied, but the reply could not be validated."""

    category = LLMErrorCategory.MALFORMED_RESPONSE


class LLMGatewayError(LLMError):
    """Every provider in the selected plan failed."""

    def __init__(
        self,
        message: str,
        *,
        attempts: list[dict[str, Any]],
        category: LLMErrorCategory | None = None,
    ) -> None:
        super().__init__(message, provider=attempts[-1]["provider"] if attempts else None)
        self.attempts = attempts
        if category is not None:
            self.category = category
