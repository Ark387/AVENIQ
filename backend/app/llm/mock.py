"""Deterministic mock provider.

Works with no network, no keys and no quota. Text replies are explicitly
labelled as mock output so they can never be mistaken for real analysis.
Structured replies are generated from the requested Pydantic schema, which
keeps downstream validation honest without inventing business records.
"""

from __future__ import annotations

import collections.abc
import enum
import json
import types
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Sequence, Union, get_args, get_origin

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.llm.base import LLMProvider, message_text

MOCK_TEXT = (
    "[mock] Deterministic offline response. No external AI provider was called "
    "and no business records were queried."
)

def _value_for(annotation: Any, depth: int = 0) -> Any:
    """Produce a deterministic, schema-shaped value for a type annotation."""
    if depth > 3 or annotation is None:
        return None

    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin is Annotated and args:
        return _value_for(args[0], depth + 1)

    if origin in (Union, types.UnionType):
        non_none = [arg for arg in args if arg is not type(None)]
        if len(non_none) != len(args):
            return None
        return _value_for(non_none[0], depth + 1) if non_none else None

    if origin is Literal:
        return args[0] if args else None

    if origin in (list, set, frozenset, tuple, collections.abc.Sequence):
        return []

    if origin is dict:
        return {}

    if isinstance(annotation, type):
        if issubclass(annotation, BaseModel):
            return _default_model(annotation, depth + 1)
        if issubclass(annotation, enum.Enum):
            first = next(iter(annotation), None)
            return first.value if isinstance(first, enum.Enum) else None
        if annotation is bool:
            return False
        if annotation is int:
            return 0
        if annotation is float:
            return 0.0
        if annotation is Decimal:
            return "0.00"
        if annotation is str:
            return "mock"
        if annotation is datetime:
            return "2026-01-01T00:00:00"
        if annotation is date:
            return "2026-01-01"
    return None


def _default_model(schema: type[BaseModel], depth: int = 0) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for name, field in schema.model_fields.items():
        if not field.is_required():
            payload[name] = field.get_default(call_default_factory=True)
        else:
            payload[name] = _value_for(field.annotation, depth)
    return payload


def mock_structured_payload(schema: type[BaseModel]) -> dict[str, Any]:
    return _default_model(schema)


class MockProvider(LLMProvider):
    name = "mock"

    def __init__(
        self,
        *,
        model: str = "aveniq-mock-v1",
        handler: Any = None,
    ) -> None:
        super().__init__(model=model, timeout_seconds=0.0)
        self._handler = handler

    @property
    def configured(self) -> bool:
        return True

    def _complete(
        self,
        messages: Sequence[BaseMessage],
        *,
        schema: type[BaseModel] | None,
    ) -> tuple[str, dict[str, Any] | None]:
        if callable(self._handler):
            text = self._handler(messages, schema)
            if not isinstance(text, str):  # pragma: no cover - defensive
                raise TypeError("Mock handler must return a string")
            return text, None

        if schema is not None:
            return json.dumps(mock_structured_payload(schema)), None

        # Echoes nothing from the prompt: a mock reply must not look like a
        # real answer about the shop.
        last_user = ""
        for message in reversed(list(messages)):
            if message_text(message).strip():
                last_user = message_text(message)
                break
        return f"{MOCK_TEXT}\nRequest length: {len(last_user)} characters.", None
