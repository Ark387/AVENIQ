"""Structured output handling.

A reply is only accepted after it parses as JSON *and* validates against the
requested Pydantic model. Nothing here trusts a provider's JSON mode.
"""

from __future__ import annotations

import json
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.llm.errors import StructuredOutputError

SchemaT = TypeVar("SchemaT", bound=BaseModel)

_FENCE_OPEN = re.compile(r"^```[A-Za-z0-9_-]*\s*")
_FENCE_CLOSE = re.compile(r"\s*```$")


def schema_instruction(schema: type[BaseModel]) -> str:
    """System instruction that pins the reply to one JSON object."""
    schema_json = json.dumps(schema.model_json_schema(), indent=2, ensure_ascii=False)
    return (
        "You must reply with a single JSON object and nothing else.\n"
        "Do not use markdown or code fences. Do not add commentary before or after the JSON.\n"
        "The object must validate against this JSON schema:\n"
        f"{schema_json}"
    )


def extract_json_object(text: str) -> str:
    """Pull the outermost JSON object out of a reply, tolerating fences/prose."""
    if not isinstance(text, str) or not text.strip():
        raise StructuredOutputError("The model returned an empty response")

    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = _FENCE_OPEN.sub("", candidate)
        candidate = _FENCE_CLOSE.sub("", candidate).strip()

    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise StructuredOutputError("The model response did not contain a JSON object")
    return candidate[start : end + 1]


def parse_structured(text: str, schema: type[SchemaT]) -> SchemaT:
    """Parse and validate a structured reply, raising StructuredOutputError."""
    blob = extract_json_object(text)
    try:
        raw = json.loads(blob)
    except json.JSONDecodeError as exc:
        raise StructuredOutputError("The model response was not valid JSON") from exc

    if not isinstance(raw, dict):
        raise StructuredOutputError("The model response was not a JSON object")

    try:
        return schema.model_validate(raw)
    except ValidationError as exc:
        problems = []
        for error in exc.errors()[:5]:
            location = ".".join(str(part) for part in error.get("loc", ())) or "<root>"
            problems.append(f"{location}: {error.get('type', 'invalid')}")
        detail = "; ".join(problems)
        raise StructuredOutputError(
            f"The model response did not match {schema.__name__} ({detail})"
        ) from exc


def repair_instruction(error: StructuredOutputError) -> str:
    """Follow-up message asking for a corrected JSON reply (no data echoed)."""
    return (
        f"Your previous reply could not be used: {error.message}. "
        "Reply again with only a single JSON object that matches the required schema."
    )
