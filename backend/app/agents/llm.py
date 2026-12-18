"""Gateway construction for the agent layer.

The only difference from the Phase 2 gateway is that MOCK mode receives the
deterministic planner, so offline demos route exactly like live mode without
any network access.
"""

from __future__ import annotations

from app.core.config import Settings
from app.llm.factory import build_providers
from app.llm.gateway import LLMGateway
from app.llm.mock import MockProvider
from app.agents.mock_planner import agent_mock_handler


def build_agent_gateway(settings: Settings) -> LLMGateway:
    providers = build_providers(settings)
    providers["mock"] = MockProvider(handler=agent_mock_handler)
    return LLMGateway(
        providers,
        mode=settings.provider_mode,
        primary=settings.primary_provider_name,
        fallback=settings.fallback_provider_name,
    )
