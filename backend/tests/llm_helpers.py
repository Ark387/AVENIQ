"""Helpers for LLM tests. All network traffic is mocked; no real calls."""

from __future__ import annotations

import json
from typing import Any, Callable

import httpx

from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider

GROQ_KEY = "gsk_test_abcdefghijklmnopqrstuvwxyz0123456789"
GEMINI_KEY = "AIzaTest_abcdefghijklmnopqrstuv"

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/test-model:generateContent"


def groq_body(content: str = "Hello from Groq", *, include_usage: bool = True) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }
    if include_usage:
        body["usage"] = {"prompt_tokens": 12, "completion_tokens": 7, "total_tokens": 19}
    return body


def gemini_body(text: str = "Hello from Gemini") -> dict[str, Any]:
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": [{"text": text}]},
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 11,
            "candidatesTokenCount": 6,
            "totalTokenCount": 17,
        },
    }


def json_response(status: int, payload: dict[str, Any]) -> httpx.Response:
    return httpx.Response(status, json=payload)


def make_groq(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    key: str = GROQ_KEY,
    timeout: float = 5.0,
) -> GroqProvider:
    return GroqProvider(
        api_key=key,
        model="test-model",
        timeout_seconds=timeout,
        transport=httpx.MockTransport(handler),
    )


def make_gemini(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    key: str = GEMINI_KEY,
    timeout: float = 5.0,
) -> GeminiProvider:
    return GeminiProvider(
        api_key=key,
        model="test-model",
        timeout_seconds=timeout,
        transport=httpx.MockTransport(handler),
    )


def body_of(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content.decode("utf-8"))
