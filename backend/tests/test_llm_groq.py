from __future__ import annotations

import httpx
import pytest
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from app.llm.errors import (
    ProviderAuthError,
    ProviderMalformedResponse,
    ProviderNetworkError,
    ProviderNotConfigured,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUpstreamError,
)
from tests.llm_helpers import (
    GROQ_KEY,
    GROQ_URL,
    body_of,
    groq_body,
    json_response,
    make_groq,
)


class Answer(BaseModel):
    answer: str


def test_successful_completion_sends_expected_request():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = request.headers
        captured["body"] = body_of(request)
        return json_response(200, groq_body("Order draft prepared."))

    response = make_groq(handler).generate(
        [SystemMessage(content="be brief"), HumanMessage(content="hello")], max_retries=0
    )

    assert captured["url"] == GROQ_URL
    assert captured["headers"]["authorization"] == f"Bearer {GROQ_KEY}"
    assert captured["body"]["model"] == "test-model"
    assert captured["body"]["messages"] == [
        {"role": "system", "content": "be brief"},
        {"role": "user", "content": "hello"},
    ]
    assert "response_format" not in captured["body"]
    assert response.text == "Order draft prepared."
    assert response.usage == {"prompt_tokens": 12, "completion_tokens": 7, "total_tokens": 19}


def test_structured_request_asks_for_json_object():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(body_of(request))
        return json_response(200, groq_body('{"answer": "ok"}'))

    response = make_groq(handler).generate(
        [HumanMessage(content="classify")], schema=Answer, max_retries=0
    )

    assert captured["response_format"] == {"type": "json_object"}
    assert response.data is not None
    assert response.data.answer == "ok"


def test_missing_key_fails_before_any_request():
    def handler(_request):  # pragma: no cover - must not be called
        raise AssertionError("no request should be sent without a key")

    provider = make_groq(handler, key="")
    with pytest.raises(ProviderNotConfigured):
        provider.generate([HumanMessage(content="hi")])


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (429, ProviderRateLimited),
        (401, ProviderAuthError),
        (403, ProviderAuthError),
        (500, ProviderUpstreamError),
        (400, ProviderUpstreamError),
    ],
)
def test_http_errors_map_to_categories(status, expected):
    provider = make_groq(
        lambda _request: json_response(status, {"error": {"message": "upstream said no"}})
    )
    with pytest.raises(expected) as excinfo:
        provider.generate([HumanMessage(content="hi")], max_retries=0)
    assert excinfo.value.status_code == status


def test_timeout_maps_to_timeout_category():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    with pytest.raises(ProviderTimeout):
        make_groq(handler).generate([HumanMessage(content="hi")])


def test_connection_failure_maps_to_network_category():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=request)

    with pytest.raises(ProviderNetworkError):
        make_groq(handler).generate([HumanMessage(content="hi")])


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"choices": []},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": "   "}}]},
    ],
)
def test_malformed_payloads_are_rejected(payload):
    provider = make_groq(lambda _request: json_response(200, payload))
    with pytest.raises(ProviderMalformedResponse):
        provider.generate([HumanMessage(content="hi")], max_retries=0)


def test_usage_is_optional():
    provider = make_groq(
        lambda _request: json_response(200, groq_body("hi", include_usage=False))
    )
    assert provider.generate([HumanMessage(content="hi")]).usage is None
