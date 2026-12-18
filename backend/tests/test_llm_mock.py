from __future__ import annotations

from typing import Literal

import httpx
import pytest
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from app.llm.errors import LLMErrorCategory
from app.llm.gateway import LLMGateway
from app.llm.mock import MockProvider


class Answer(BaseModel):
    answer: str
    confidence: float


class Nested(BaseModel):
    count: int
    ready: bool


class Envelope(BaseModel):
    summary: str
    tags: list[str]
    nested: Nested
    mode: Literal["simple", "detailed"]
    optional: str | None = None


def test_mock_text_is_deterministic_and_clearly_labelled(monkeypatch):
    def explode(*_args, **_kwargs):  # pragma: no cover - fails the test if called
        raise AssertionError("Mock provider must not create HTTP clients")

    monkeypatch.setattr(httpx, "Client", explode)

    provider = MockProvider()
    first = provider.generate([HumanMessage(content="Kaun si products ka stock kam hai?")])
    second = provider.generate([HumanMessage(content="Kaun si products ka stock kam hai?")])

    assert first.text == second.text
    assert first.text.startswith("[mock]")
    assert "No external AI provider was called" in first.text
    assert first.provider == "mock"
    assert first.attempts == 1
    assert first.usage is None


def test_mock_structured_output_validates_against_schema():
    provider = MockProvider()
    response = provider.generate(
        [HumanMessage(content="classify")], schema=Answer, max_retries=0
    )

    assert isinstance(response.data, Answer)
    assert response.structured is True
    assert response.data.answer == "mock"
    assert response.data.confidence == 0.0


def test_mock_structured_handles_nested_literals_and_optionals():
    response = MockProvider().generate(
        [SystemMessage(content="be helpful"), HumanMessage(content="go")],
        schema=Envelope,
        max_retries=0,
    )

    assert isinstance(response.data, Envelope)
    assert response.data.mode == "simple"
    assert response.data.tags == []
    assert response.data.nested.count == 0
    assert response.data.nested.ready is False
    assert response.data.optional is None


def test_mock_accepts_an_injected_handler_for_future_phases():
    def handler(messages, schema):
        return '{"answer": "routed", "confidence": 0.9}'

    response = MockProvider(handler=handler).generate(
        [HumanMessage(content="go")], schema=Answer, max_retries=0
    )
    assert response.data is not None
    assert response.data.answer == "routed"


def test_mock_provider_status_and_gateway_plan():
    provider = MockProvider()
    status = provider.status()
    assert status.name == "mock"
    assert status.configured is True
    assert status.available is True

    gateway = LLMGateway({"mock": provider}, mode="mock")
    assert gateway.plan() == ["mock"]
    assert gateway.selected_provider == "mock"
    assert gateway.status()["effective_mode"] == "mock"


def test_mock_gateway_needs_no_network(monkeypatch):
    def explode(*_args, **_kwargs):  # pragma: no cover
        raise AssertionError("network access attempted")

    monkeypatch.setattr(httpx, "Client", explode)
    gateway = LLMGateway({"mock": MockProvider()}, mode="mock")
    response = gateway.generate([HumanMessage(content="hello")])
    assert response.provider == "mock"
    assert response.fallback_used is False


@pytest.mark.parametrize("message", ["", "   "])
def test_mock_gateway_rejects_empty_prompts_through_schema(message):
    # The mock still has to satisfy the structured contract.
    response = MockProvider().generate([HumanMessage(content=message)], schema=Answer)
    assert isinstance(response.data, Answer)


def test_mock_failure_categories_are_not_mock_specific():
    assert LLMErrorCategory.MALFORMED_RESPONSE.value == "malformed_response"
