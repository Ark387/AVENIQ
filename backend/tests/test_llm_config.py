from __future__ import annotations

import logging
from pathlib import Path

import pytest

from app.core.config import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def test_defaults_are_offline_and_safe():
    settings = _settings()
    assert settings.provider_mode == "mock"
    assert settings.effective_llm_mode == "mock"
    assert settings.primary_provider_name == "groq"
    assert settings.fallback_provider_name == "gemini"
    assert settings.groq_configured is False
    assert settings.gemini_configured is False


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("MOCK", "mock"),
        (" Groq ", "groq"),
        ("gemini", "gemini"),
        ("AUTO", "auto"),
        ("live", "auto"),
        ("offline", "mock"),
    ],
)
def test_mode_normalisation(raw, expected):
    assert _settings(llm_mode=raw).provider_mode == expected


def test_invalid_mode_falls_back_to_mock_with_a_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="aveniq.llm"):
        assert _settings(llm_mode="cerebras").provider_mode == "mock"
    assert "Unknown LLM_MODE" in caplog.text


def test_auto_degrades_without_keys_but_explicit_modes_do_not():
    assert _settings(llm_mode="auto").effective_llm_mode == "mock"
    assert _settings(llm_mode="auto", groq_api_key="x").effective_llm_mode == "auto"
    # Explicit selection is reported honestly even when the key is missing.
    assert _settings(llm_mode="groq").effective_llm_mode == "groq"
    assert _settings(llm_mode="gemini").effective_llm_mode == "gemini"


def test_provider_names_are_validated():
    assert _settings(llm_primary_provider="cerebras").primary_provider_name == "groq"
    assert _settings(llm_primary_provider="GEMINI").primary_provider_name == "gemini"
    assert _settings(llm_fallback_provider="none").fallback_provider_name is None
    assert _settings(llm_fallback_provider="").fallback_provider_name is None
    assert (
        _settings(llm_primary_provider="groq", llm_fallback_provider="groq").fallback_provider_name
        is None
    )
    assert (
        _settings(llm_primary_provider="groq", llm_fallback_provider="gpt").fallback_provider_name
        is None
    )


def test_env_example_uses_placeholders_and_documents_new_keys():
    content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")

    assert "LLM_MODE=mock" in content
    assert "LLM_PRIMARY_PROVIDER=groq" in content
    assert "LLM_FALLBACK_PROVIDER=gemini" in content
    assert "LLM_TIMEOUT_SECONDS=20" in content
    assert "GROQ_API_KEY=\n" in content or "GROQ_API_KEY=" in content
    assert "GEMINI_API_KEY=\n" in content or "GEMINI_API_KEY=" in content

    for line in content.splitlines():
        if line.startswith(("GROQ_API_KEY=", "GEMINI_API_KEY=")):
            assert line.split("=", 1)[1].strip() == ""
