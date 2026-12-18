"""Common provider interface.

Hosted and mock providers implement ``_complete`` only. Prompt shaping,
structured-output validation, bounded repair attempts and error context are
handled once here, so every provider behaves identically.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any, Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from app.llm.errors import (
    ProviderMalformedResponse,
    ProviderNotConfigured,
    StructuredOutputError,
)
from app.llm.log import log_event
from app.llm.structured import (
    parse_structured,
    repair_instruction,
    schema_instruction,
)

MAX_REPAIR_ATTEMPTS = 2


@dataclass(frozen=True)
class ProviderStatus:
    name: str
    model: str
    configured: bool
    available: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "model": self.model,
            "configured": self.configured,
            "available": self.available,
        }


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    latency_ms: int
    attempts: int
    usage: dict[str, Any] | None = None
    data: BaseModel | None = None
    fallback_used: bool = False
    path: list[str] = field(default_factory=list)

    @property
    def structured(self) -> bool:
        return self.data is not None


def message_role(message: BaseMessage) -> str:
    """Normalise LangChain messages to system/user/assistant."""
    if isinstance(message, SystemMessage):
        return "system"
    if isinstance(message, HumanMessage):
        return "user"
    if isinstance(message, AIMessage):
        return "assistant"
    return {"human": "user", "ai": "assistant", "system": "system"}.get(
        getattr(message, "type", "user"), "user"
    )


def message_text(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        return "".join(parts)
    return str(content)


class LLMProvider(ABC):
    name: str = "provider"

    def __init__(self, *, model: str, timeout_seconds: float = 20.0) -> None:
        self.model = model
        self.timeout_seconds = timeout_seconds

    @property
    @abstractmethod
    def configured(self) -> bool:
        """True when the provider has everything it needs to be attempted."""

    @property
    def available(self) -> bool:
        """Ready to attempt. Remote health is only known once called."""
        return self.configured

    def status(self) -> ProviderStatus:
        return ProviderStatus(
            name=self.name,
            model=self.model,
            configured=self.configured,
            available=self.available,
        )

    @abstractmethod
    def _complete(
        self,
        messages: Sequence[BaseMessage],
        *,
        schema: type[BaseModel] | None,
    ) -> tuple[str, dict[str, Any] | None]:
        """Perform one model call and return raw text plus usage metadata."""

    def generate(
        self,
        messages: Sequence[BaseMessage],
        *,
        schema: type[BaseModel] | None = None,
        max_retries: int | None = None,
    ) -> LLMResponse:
        """Run one model call, validating/repairing structured output if asked."""
        if not self.configured:
            raise ProviderNotConfigured(
                f"{self.name} is not configured", provider=self.name, model=self.model
            )

        retries = 1 if max_retries is None else max(0, min(int(max_retries), MAX_REPAIR_ATTEMPTS))
        conversation: list[BaseMessage] = list(messages)
        if schema is not None:
            conversation.insert(0, SystemMessage(content=schema_instruction(schema)))

        started = perf_counter()
        last_error: ProviderMalformedResponse | None = None

        for attempt in range(retries + 1):
            text, usage = self._complete(conversation, schema=schema)
            latency_ms = int((perf_counter() - started) * 1000)

            if schema is None:
                log_event(
                    "complete",
                    provider=self.name,
                    model=self.model,
                    latency_ms=latency_ms,
                    attempts=attempt + 1,
                    structured=False,
                )
                return LLMResponse(
                    text=text.strip(),
                    provider=self.name,
                    model=self.model,
                    latency_ms=latency_ms,
                    attempts=attempt + 1,
                    usage=usage,
                    path=[self.name],
                )

            try:
                data = parse_structured(text, schema)
            except StructuredOutputError as exc:
                last_error = ProviderMalformedResponse(
                    str(exc), provider=self.name, model=self.model
                )
                log_event(
                    "invalid_structured_output",
                    level=30,
                    provider=self.name,
                    model=self.model,
                    attempt=attempt + 1,
                )
                if attempt < retries:
                    conversation = [
                        *conversation,
                        AIMessage(content=text),
                        HumanMessage(content=repair_instruction(last_error)),
                    ]
                    continue
                raise last_error from exc

            log_event(
                "complete",
                provider=self.name,
                model=self.model,
                latency_ms=latency_ms,
                attempts=attempt + 1,
                structured=True,
            )
            return LLMResponse(
                text=text.strip(),
                provider=self.name,
                model=self.model,
                latency_ms=latency_ms,
                attempts=attempt + 1,
                usage=usage,
                data=data,
                path=[self.name],
            )

        raise last_error or ProviderMalformedResponse(  # pragma: no cover - defensive
            "Structured output failed", provider=self.name, model=self.model
        )
