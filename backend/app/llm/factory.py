"""Provider construction from configuration."""

from __future__ import annotations

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.llm.base import LLMProvider
from app.llm.gateway import LLMGateway
from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider
from app.llm.mock import MockProvider


def build_providers(settings: Settings) -> dict[str, LLMProvider]:
    """Build every known provider once; unconfigured ones simply report so."""
    return {
        "groq": GroqProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            timeout_seconds=settings.llm_timeout_seconds,
        ),
        "gemini": GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            timeout_seconds=settings.llm_timeout_seconds,
        ),
        "mock": MockProvider(),
    }


def build_gateway(settings: Settings) -> LLMGateway:
    return LLMGateway(
        build_providers(settings),
        mode=settings.provider_mode,
        primary=settings.primary_provider_name,
        fallback=settings.fallback_provider_name,
    )


@lru_cache(maxsize=1)
def get_default_gateway() -> LLMGateway:
    return build_gateway(get_settings())
