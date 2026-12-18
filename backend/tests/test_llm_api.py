from __future__ import annotations

import logging

import httpx
import pytest

from app.api.deps import get_llm_gateway
from app.llm.gateway import LLMGateway
from app.llm.mock import MockProvider
from app.main import app
from tests.llm_helpers import make_gemini, make_groq, json_response

STATUS_URL = "/api/v1/system/providers/status"
PROBE_URL = "/api/v1/system/providers/probe"
CANARY = "gsk_LEAKCANARY0123456789abcdef"


def _gateway(mode: str = "mock", *, groq=None, gemini=None) -> LLMGateway:
    return LLMGateway(
        {
            "mock": MockProvider(),
            "groq": groq or make_groq(lambda _r: json_response(500, {}), key=""),
            "gemini": gemini or make_gemini(lambda _r: json_response(500, {}), key=""),
        },
        mode=mode,
    )


def _override(gateway: LLMGateway) -> None:
    app.dependency_overrides[get_llm_gateway] = lambda: gateway


def test_status_requires_authentication(client):
    assert client.get(STATUS_URL).status_code == 401


def test_status_in_mock_mode(client, demo):
    _override(_gateway("mock"))
    response = client.get(STATUS_URL, headers=demo["owner_headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "mock"
    assert body["effective_mode"] == "mock"
    assert body["selected_provider"] == "mock"
    assert body["fallback_enabled"] is False
    assert body["last_error"] is None
    providers = {provider["name"]: provider for provider in body["providers"]}
    assert providers["groq"]["configured"] is False
    assert providers["groq"]["available"] is False
    assert providers["mock"]["available"] is True


def test_status_reports_credentials_configured_without_leaking_them(client, demo):
    _override(
        _gateway(
            "auto",
            groq=make_groq(lambda _r: json_response(200, {}), key=CANARY),
            gemini=make_gemini(lambda _r: json_response(200, {}), key="AIzaCanary_0123456789"),
        )
    )
    response = client.get(STATUS_URL, headers=demo["owner_headers"])
    body = response.json()

    providers = {provider["name"]: provider for provider in body["providers"]}
    assert providers["groq"]["configured"] is True
    assert providers["groq"]["available"] is True
    assert providers["gemini"]["configured"] is True
    assert body["selected_provider"] == "groq"
    assert body["fallback_enabled"] is True

    assert CANARY not in response.text
    assert "AIzaCanary" not in response.text
    assert "api_key" not in response.text.lower()


def test_probe_is_owner_only(client, demo):
    _override(_gateway("mock"))

    denied = client.post(PROBE_URL, json={"prompt": "ping"}, headers=demo["staff_headers"])
    assert denied.status_code == 403

    allowed = client.post(
        PROBE_URL, json={"prompt": "ping"}, headers=demo["owner_headers"]
    )
    assert allowed.status_code == 200
    body = allowed.json()
    assert body["provider"] == "mock"
    assert body["mock"] is True
    assert body["fallback_used"] is False
    assert body["attempts"] == 1
    assert body["output"].startswith("[mock]")


def test_probe_requires_authentication(client):
    assert client.post(PROBE_URL, json={"prompt": "ping"}).status_code == 401


def test_provider_failure_returns_503_without_secrets(client, demo, caplog):
    def rate_limited(_request: httpx.Request) -> httpx.Response:
        return json_response(429, {"error": {"message": "rate limit reached"}})

    gateway = _gateway(
        "groq",
        groq=make_groq(rate_limited, key=CANARY),
    )
    _override(gateway)

    with caplog.at_level(logging.DEBUG, logger="aveniq.llm"):
        response = client.post(
            PROBE_URL, json={"prompt": "ping"}, headers=demo["owner_headers"]
        )

    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "llm_unavailable"
    assert body["category"] == "rate_limit"
    assert body["attempts"] == [
        {"provider": "groq", "model": "test-model", "category": "rate_limit", "status_code": 429}
    ]

    assert CANARY not in response.text
    assert CANARY not in caplog.text
    assert "provider_failed" in caplog.text
    assert "rate_limit" in caplog.text

    # The failure is remembered for the status endpoint.
    status = client.get(STATUS_URL, headers=demo["owner_headers"])
    assert status.status_code == 200
    assert status.json()["last_error"]["category"] == "rate_limit"
    assert CANARY not in status.text


def test_authentication_failure_is_reported_as_authentication(client, demo):
    gateway = _gateway(
        "gemini", gemini=make_gemini(lambda _r: json_response(401, {"error": {"message": "bad key"}}))
    )
    _override(gateway)

    response = client.post(
        PROBE_URL, json={"prompt": "ping"}, headers=demo["owner_headers"]
    )
    assert response.status_code == 503
    assert response.json()["attempts"][0]["category"] == "authentication"


def test_safe_settings_endpoint_exposes_no_credentials(client, demo):
    response = client.get("/api/v1/system/settings", headers=demo["owner_headers"])
    assert response.status_code == 200
    body = response.json()
    assert body["currency"] == "PKR"
    assert "key" not in str(body).lower()
