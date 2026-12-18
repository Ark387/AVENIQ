"""Centralised LLM logging with secret redaction.

Only operational metadata is logged: provider, model, latency, attempt count
and error category. Prompts and completions are never logged because they can
contain customer data.
"""

from __future__ import annotations

import logging
import re

LOGGER_NAME = "aveniq.llm"
logger = logging.getLogger(LOGGER_NAME)

# Common API-key shapes. Redaction is defence in depth: keys are never passed
# into log fields in the first place.
_SECRET_PATTERN = re.compile(
    r"(gsk_[A-Za-z0-9_\-]{8,}|AIza[0-9A-Za-z_\-]{10,}|sk-[A-Za-z0-9_\-]{8,})"
)


def redact(text: str) -> str:
    return _SECRET_PATTERN.sub("[redacted]", text or "")


def log_event(event: str, *, level: int = logging.INFO, **fields: object) -> None:
    parts = [f"{key}={redact(str(value))}" for key, value in fields.items() if value is not None]
    logger.log(level, "llm.%s %s", event, " ".join(parts))
