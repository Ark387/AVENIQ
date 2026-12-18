from __future__ import annotations

from fastapi import APIRouter, Depends
from langchain_core.messages import HumanMessage, SystemMessage

from app.api.deps import get_current_user, get_llm_gateway, get_owner
from app.core.config import get_settings
from app.llm.gateway import LLMGateway
from app.models import User
from app.schemas.system import LLMStatusOut, ProbeOut, ProbeRequest

router = APIRouter(prefix="/system", tags=["system"])

_PROBE_SYSTEM_PROMPT = (
    "You are the AVENIQ connectivity probe. Reply with one short sentence. "
    "Do not claim to have access to shop data, customers, orders or inventory."
)


@router.get("/providers/status", response_model=LLMStatusOut)
def providers_status(
    user: User = Depends(get_current_user),
    gateway: LLMGateway = Depends(get_llm_gateway),
) -> LLMStatusOut:
    """Report provider configuration. Never includes credentials."""
    return LLMStatusOut.model_validate(gateway.status())


@router.post("/providers/probe", response_model=ProbeOut)
def probe_provider(
    payload: ProbeRequest,
    user: User = Depends(get_owner),
    gateway: LLMGateway = Depends(get_llm_gateway),
) -> ProbeOut:
    """Owner-only connectivity test. Not an agent endpoint.

    Makes at most one attempt per provider in the configured plan and never
    reads or writes business records.
    """
    response = gateway.generate(
        [
            SystemMessage(content=_PROBE_SYSTEM_PROMPT),
            HumanMessage(content=payload.prompt),
        ],
        max_retries=0,
    )
    return ProbeOut(
        provider=response.provider,
        model=response.model,
        mock=response.provider == "mock",
        fallback_used=response.fallback_used,
        latency_ms=response.latency_ms,
        attempts=response.attempts,
        output=response.text[:1000],
        usage=response.usage,
    )


@router.get("/settings")
def safe_settings(user: User = Depends(get_current_user)) -> dict:
    """Non-sensitive UI configuration (currency, mode labels)."""
    settings = get_settings()
    return {
        "currency": settings.default_currency,
        "llm_mode": settings.effective_llm_mode,
        "llm_timeout_seconds": settings.llm_timeout_seconds,
    }
