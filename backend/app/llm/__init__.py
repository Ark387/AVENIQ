"""AVENIQ LLM provider infrastructure.

Provider-specific code lives in groq.py / gemini.py / mock.py. Everything else
(business services, eventual LangGraph agents) depends only on LLMGateway and
the LLMProvider interface.
"""

from app.llm.base import LLMProvider, LLMResponse, ProviderStatus
from app.llm.errors import (
    LLMError,
    LLMErrorCategory,
    LLMGatewayError,
    ProviderAuthError,
    ProviderMalformedResponse,
    ProviderNetworkError,
    ProviderNotConfigured,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUpstreamError,
    StructuredOutputError,
)
from app.llm.factory import build_gateway, build_providers, get_default_gateway
from app.llm.gateway import LLMGateway
from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider
from app.llm.mock import MockProvider

__all__ = [
    "GeminiProvider",
    "GroqProvider",
    "LLMError",
    "LLMErrorCategory",
    "LLMGateway",
    "LLMGatewayError",
    "LLMProvider",
    "LLMResponse",
    "MockProvider",
    "ProviderAuthError",
    "ProviderMalformedResponse",
    "ProviderNetworkError",
    "ProviderNotConfigured",
    "ProviderRateLimited",
    "ProviderStatus",
    "ProviderTimeout",
    "ProviderUpstreamError",
    "StructuredOutputError",
    "build_gateway",
    "build_providers",
    "get_default_gateway",
]
