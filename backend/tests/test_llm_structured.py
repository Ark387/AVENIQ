from __future__ import annotations

import json

import httpx
import pytest
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from app.llm.errors import ProviderMalformedResponse, StructuredOutputError
from app.llm.structured import extract_json_object, parse_structured
from tests.llm_helpers import body_of, groq_body, json_response, make_groq


class Answer(BaseModel):
    answer: str
    confidence: float


def test_extracts_fenced_json():
    text = '```json\n{"answer": "ok", "confidence": 0.5}\n```'
    parsed = parse_structured(text, Answer)
    assert parsed.answer == "ok"


def test_extracts_json_from_prose():
    text = 'Sure, here it is: {"answer": "ok", "confidence": 0.5} Hope that helps.'
    assert parse_structured(text, Answer).confidence == 0.5


@pytest.mark.parametrize(
    "text",
    ["", "   ", "no json at all", '{"answer": "ok"', "[1, 2, 3]", "null"],
)
def test_rejects_missing_or_non_object_json(text):
    with pytest.raises(StructuredOutputError):
        parse_structured(text, Answer)


def test_rejects_invalid_json_syntax():
    with pytest.raises(StructuredOutputError):
        parse_structured('{"answer": "ok", "confidence": }', Answer)


def test_rejects_schema_violations_with_field_detail():
    with pytest.raises(StructuredOutputError) as excinfo:
        parse_structured('{"answer": "ok", "confidence": "high"}', Answer)
    assert "confidence" in str(excinfo.value)
    assert "did not match Answer" in str(excinfo.value)


def test_provider_raises_malformed_for_unvalidatable_text():
    provider = make_groq(lambda _request: json_response(200, groq_body("not json")))
    with pytest.raises(ProviderMalformedResponse) as excinfo:
        provider.generate([HumanMessage(content="go")], schema=Answer, max_retries=0)
    assert excinfo.value.category.value == "malformed_response"
    assert excinfo.value.provider == "groq"


def test_repair_retry_recovers_and_is_bounded():
    calls: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(body_of(request))
        if len(calls) == 1:
            return json_response(200, groq_body("sorry, here you go:"))
        return json_response(200, groq_body(json.dumps({"answer": "ok", "confidence": 0.8})))

    response = make_groq(handler).generate(
        [HumanMessage(content="go")], schema=Answer, max_retries=1
    )

    assert response.attempts == 2
    assert response.data is not None
    assert response.data.answer == "ok"
    assert len(calls) == 2
    # The follow-up turn explains the failure without echoing business data.
    assert "could not be used" in calls[1]["messages"][-1]["content"]


def test_repair_attempts_are_capped():
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return json_response(200, groq_body("still not json"))

    provider = make_groq(handler)
    with pytest.raises(ProviderMalformedResponse):
        provider.generate([HumanMessage(content="go")], schema=Answer, max_retries=1)
    assert calls == 2


def test_zero_retries_means_one_attempt():
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return json_response(200, groq_body("nope"))

    with pytest.raises(ProviderMalformedResponse):
        make_groq(handler).generate([HumanMessage(content="go")], schema=Answer, max_retries=0)
    assert calls == 1


def test_plain_text_skips_validation_entirely():
    provider = make_groq(lambda _request: json_response(200, groq_body("just prose")))
    response = provider.generate([HumanMessage(content="go")], max_retries=0)
    assert response.text == "just prose"
    assert response.data is None
    assert response.structured is False
