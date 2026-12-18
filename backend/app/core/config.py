"""AVENIQ runtime configuration.

Every value below has a safe local default so the application runs with no
.env file at all. Real secrets are only ever supplied through environment
variables or an untracked .env file.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"

VALID_LLM_MODES = {"mock", "groq", "gemini", "auto"}
HOSTED_PROVIDERS = {"groq", "gemini"}
# Backwards compatibility with the Phase 0 LLM_MODE=live value.
_MODE_ALIASES = {"live": "auto", "offline": "mock"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Product identity
    app_name: str = "AVENIQ"
    app_version: str = "0.1.0"
    environment: str = "development"

    # Storage (SQLite only for the local MVP)
    database_url: str = f"sqlite:///{(DATA_DIR / 'aveniq.db').as_posix()}"
    checkpoint_database_url: str = f"sqlite:///{(DATA_DIR / 'checkpoints.db').as_posix()}"

    # Auth (overridden by JWT_SECRET in .env for anything beyond local use)
    jwt_secret: str = "aveniq-local-development-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # LLM providers. "mock" keeps AVENIQ fully usable with zero API quota.
    # mode: mock | groq | gemini | auto ("live" is accepted as an alias for auto)
    llm_mode: str = "mock"
    llm_primary_provider: str = "groq"
    llm_fallback_provider: str = "gemini"
    groq_api_key: str = ""
    gemini_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    gemini_model: str = "gemini-2.0-flash"
    llm_timeout_seconds: float = 20.0
    # Bounded structured-output repair attempts (0-2); never a network retry.
    llm_max_retries: int = 1

    # CORS / frontend
    frontend_origin: str = "http://127.0.0.1:5173"

    # Agent execution / streaming (local MVP, single process)
    agent_queue_capacity: int = 8
    # Let a hosted model reword informational answers (facts stay database-derived).
    agent_natural_responses: bool = True
    agent_sse_poll_seconds: float = 0.7
    agent_sse_timeout_seconds: int = 900

    # Shop defaults
    default_currency: str = "PKR"

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key.strip())

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def provider_mode(self) -> str:
        """Normalised mode. Unknown values fall back to the safe offline mode."""
        raw = (self.llm_mode or "").strip().lower()
        mode = _MODE_ALIASES.get(raw, raw)
        if mode not in VALID_LLM_MODES:
            logging.getLogger("aveniq.llm").warning(
                "Unknown LLM_MODE %r; using mock mode", self.llm_mode
            )
            return "mock"
        return mode

    @property
    def primary_provider_name(self) -> str:
        name = (self.llm_primary_provider or "").strip().lower()
        return name if name in HOSTED_PROVIDERS else "groq"

    @property
    def fallback_provider_name(self) -> str | None:
        name = (self.llm_fallback_provider or "").strip().lower()
        if name in {"", "none", "off", "disabled"}:
            return None
        if name not in HOSTED_PROVIDERS or name == self.primary_provider_name:
            return None
        return name

    @property
    def effective_llm_mode(self) -> str:
        """What a gateway call would actually use.

        AUTO with no keys degrades to mock so the app stays usable. Explicit
        groq/gemini modes are never silently replaced.
        """
        mode = self.provider_mode
        if mode == "auto":
            return "auto" if (self.groq_configured or self.gemini_configured) else "mock"
        return mode


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
