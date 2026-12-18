from __future__ import annotations

import httpx
import pytest
from langchain_core.messages import HumanMessage

from app.llm.errors import LLMErrorCategory, LLMGatewayError
from app.llm.gateway import LLMGateway
from app.llm.mock import MockProvider
from tests.llm_helpers import (
    gemini_body,
    groq_body,
    json_response,
    make_gemini,
    make_groq,
)


def _unconfigured_groq():
    return make_groq(lambda _request: json_response(500, {}), key="")


def _unconfigured_gemini():
    return make_gemini(lambda _request: json_response(500, {}), key="")


def _ok_groq(text: str = "groq ok"):
    return make_groq(lambda _request: json_response(200, groq_body(text)))


def _ok_gemini(text: str = "gemini ok"):
    return make_gemini(lambda _request: json_response(200, gemini_body(text)))


def _gateway(mode: str, *, groq=None, gemini=None, primary="groq", fallback="gemini"):
    return LLMGateway(
        {
            "mock": MockProvider(),
            "groq": groq or _unconfigured_groq(),
            "gemini": gemini or _unconfigured_gemini(),
        },
        mode=mode,
        primary=primary,
        fallback=fallback,
    )


def test_mock_mode_ignores_configured_hosted_providers():
    gateway = _gateway("mock", groq=_ok_groq(), gemini=_ok_gemini())
    assert gateway.plan() == ["mock"]
    response = gateway.generate([HumanMessage(content="hi")])
    assert response.provider == "mock"


def test_auto_with_no_keys_degrades_to_mock():
    gateway = _gateway("auto")
    assert gateway.plan() == ["mock"]
    assert gateway.status()["effective_mode"] == "mock"
    assert gateway.generate([HumanMessage(content="hi")]).provider == "mock"


def test_explicit_provider_never_falls_back():
    gateway = _gateway(
        "groq",
        groq=make_groq(lambda _request: json_response(429, {"error": {"message": "slow down"}})),
        gemini=_ok_gemini(),
    )
    assert gateway.plan() == ["groq"]

    with pytest.raises(LLMGatewayError) as excinfo:
        gateway.generate([HumanMessage(content="hi")])

    assert len(excinfo.value.attempts) == 1
    assert excinfo.value.attempts[0]["provider"] == "groq"
    assert excinfo.value.category == LLMErrorCategory.RATE_LIMIT
    assert gateway.last_error()["category"] == "rate_limit"


def test_auto_falls_back_once_on_rate_limit():
    gateway = _gateway(
        "auto",
        groq=make_groq(lambda _request: json_response(429, {"error": {"message": "slow down"}})),
        gemini=_ok_gemini("gemini answered"),
    )
    assert gateway.plan() == ["groq", "gemini"]

    response = gateway.generate([HumanMessage(content="hi")])

    assert response.provider == "gemini"
    assert response.fallback_used is True
    assert response.path == ["groq", "gemini"]
    assert gateway.status()["last_error"]["category"] == "rate_limit"
    assert gateway.status()["last_error"]["provider"] == "groq"


def test_auto_falls_back_on_timeout():
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    gateway = _gateway("auto", groq=make_groq(slow), gemini=_ok_gemini())
    response = gateway.generate([HumanMessage(content="hi")])

    assert response.provider == "gemini"
    assert response.fallback_used is True


def test_auto_skips_unconfigured_primary_via_fallback():
    gateway = _gateway("auto", groq=_unconfigured_groq(), gemini=_ok_gemini())
    response = gateway.generate([HumanMessage(content="hi")])

    assert response.provider == "gemini"
    assert response.attempts == 1
    assert gateway.last_error()["category"] == "not_configured"


def test_both_providers_unavailable_reports_both_attempts():
    gateway = _gateway(
        "auto",
        groq=make_groq(lambda _request: json_response(500, {})),
        gemini=make_gemini(lambda _request: json_response(503, {})),
    )

    with pytest.raises(LLMGatewayError) as excinfo:
        gateway.generate([HumanMessage(content="hi")])

    attempts = excinfo.value.attempts
    assert [attempt["provider"] for attempt in attempts] == ["groq", "gemini"]
    assert all(attempt["category"] == "upstream_error" for attempt in attempts)
    assert "No AI provider could answer" in str(excinfo.value)
    # At most one fallback attempt, no loops.
    assert len(attempts) == 2


def test_fallback_disabled_by_configuration():
    gateway = _gateway(
        "auto",
        groq=make_groq(lambda _request: json_response(429, {})),
        gemini=_ok_gemini(),
        fallback=None,
    )
    assert gateway.plan() == ["groq"]
    assert gateway.fallback_enabled is False
    with pytest.raises(LLMGatewayError) as excinfo:
        gateway.generate([HumanMessage(content="hi")])
    assert len(excinfo.value.attempts) == 1


def test_status_reports_roles_and_credentials_without_secrets():
    gateway = _gateway("auto", groq=_ok_groq())
    status = gateway.status()

    assert status["mode"] == "auto"
    assert status["selected_provider"] == "groq"
    assert status["fallback_enabled"] is True
    by_name = {provider["name"]: provider for provider in status["providers"]}
    assert by_name["groq"]["configured"] is True
    assert by_name["groq"]["role"] == "primary"
    assert by_name["gemini"]["configured"] is False
    assert by_name["mock"]["role"] == "offline"
    assert "gsk_" not in str(status)


def test_unknown_mode_defaults_to_mock():
    gateway = LLMGateway({"mock": MockProvider()}, mode="banana")
    assert gateway.mode == "mock"
    assert gateway.plan() == ["mock"]
