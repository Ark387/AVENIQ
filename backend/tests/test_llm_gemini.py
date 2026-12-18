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
    GEMINI_KEY,
    GEMINI_URL,
    body_of,
    gemini_body,
    json_response,
    make_gemini,
)


class Answer(BaseModel):
    answer: str


def test_successful_completion_uses_header_key_and_system_instruction():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = request.headers
        captured["body"] = body_of(request)
        return json_response(200, gemini_body("Khata balance is 1,500 PKR."))

    response = make_gemini(handler).generate(
        [SystemMessage(content="be brief"), HumanMessage(content="hello")], max_retries=0
    )

    assert captured["url"] == GEMINI_URL
    assert captured["headers"]["x-goog-api-key"] == GEMINI_KEY
    assert "key=" not in captured["url"]
    assert captured["body"]["systemInstruction"] == {"parts": [{"text": "be brief"}]}
    assert captured["body"]["contents"] == [{"role": "user", "parts": [{"text": "hello"}]}]
    assert response.text == "Khata balance is 1,500 PKR."
    assert response.usage == {"prompt_tokens": 11, "completion_tokens": 6, "total_tokens": 17}


def test_structured_request_sets_response_mime_type():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(body_of(request))
        return json_response(200, gemini_body('{"answer": "ok"}'))

    response = make_gemini(handler).generate(
        [HumanMessage(content="classify")], schema=Answer, max_retries=0
    )

    assert captured["generationConfig"]["responseMimeType"] == "application/json"
    assert response.data is not None and response.data.answer == "ok"


def test_multiple_parts_are_joined():
    body = {"candidates": [{"content": {"parts": [{"text": "Hello "}, {"text": "world"}]}}]}
    provider = make_gemini(lambda _request: json_response(200, body))
    assert provider.generate([HumanMessage(content="hi")]).text == "Hello world"


def test_missing_key_fails_before_any_request():
    def handler(_request):  # pragma: no cover
        raise AssertionError("no request should be sent without a key")

    provider = make_gemini(handler, key="")
    with pytest.raises(ProviderNotConfigured):
        provider.generate([HumanMessage(content="hi")])


@pytest.mark.parametrize(
    ("status", "payload", "expected"),
    [
        (429, {"error": {"message": "quota"}}, ProviderRateLimited),
        (401, {"error": {"message": "unauthorized"}}, ProviderAuthError),
        (403, {"error": {"message": "forbidden"}}, ProviderAuthError),
        (400, {"error": {"message": "API key not valid. Please pass a valid API key."}}, ProviderAuthError),
        (500, {"error": {"message": "internal"}}, ProviderUpstreamError),
        (404, {"error": {"message": "model not found"}}, ProviderUpstreamError),
    ],
)
def test_http_errors_map_to_categories(status, payload, expected):
    provider = make_gemini(lambda _request: json_response(status, payload))
    with pytest.raises(expected) as excinfo:
        provider.generate([HumanMessage(content="hi")], max_retries=0)
    assert excinfo.value.status_code == status


def test_timeout_maps_to_timeout_category():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    with pytest.raises(ProviderTimeout):
        make_gemini(handler).generate([HumanMessage(content="hi")])


def test_network_failure_maps_to_network_category():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns", request=request)

    with pytest.raises(ProviderNetworkError):
        make_gemini(handler).generate([HumanMessage(content="hi")])


@pytest.mark.parametrize(
    "payload",
    [{}, {"candidates": []}, {"candidates": [{"content": {"parts": []}}]}],
)
def test_missing_candidates_are_malformed(payload):
    provider = make_gemini(lambda _request: json_response(200, payload))
    with pytest.raises(ProviderMalformedResponse):
        provider.generate([HumanMessage(content="hi")], max_retries=0)
