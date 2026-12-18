from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProviderStateOut(BaseModel):
    name: str
    role: str
    model: str
    configured: bool
    available: bool


class LastLLMErrorOut(BaseModel):
    category: str
    provider: str | None
    at: str


class LLMStatusOut(BaseModel):
    mode: str
    effective_mode: str
    primary_provider: str
    fallback_provider: str | None
    selected_provider: str
    fallback_enabled: bool
    providers: list[ProviderStateOut]
    last_error: LastLLMErrorOut | None = None


class ProbeRequest(BaseModel):
    prompt: str = Field(
        default="Reply with one short sentence confirming the connection works.",
        min_length=1,
        max_length=500,
    )


class ProbeOut(BaseModel):
    provider: str
    model: str
    mock: bool
    fallback_used: bool
    latency_ms: int
    attempts: int
    output: str
    usage: dict[str, Any] | None = None
