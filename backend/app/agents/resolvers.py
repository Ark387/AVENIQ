"""Resolve a user-supplied name to exactly one database record.

Ambiguity always produces a clarification request; nothing is guessed,
especially before a financial action.
"""

from __future__ import annotations

from typing import Any


def _tokens(value: str) -> list[str]:
    return [token for token in value.lower().replace("-", " ").split() if token]


def _token_matches(text: str, token: str) -> bool:
    lowered = text.lower()
    if token in lowered:
        return True
    # Singular/plural both ways: "shirt" matches "Shirts" and "chargers" matches "Charger".
    variants = {token[:-1] if token.endswith("s") else token, token + "s"}
    if any(len(variant) > 1 and variant in lowered for variant in variants):
        return True
    # Prefix match so "charg" or "powers" still finds "20W Fast Charger" / "Power Bank".
    if len(token) >= 4 and any(word.startswith(token) for word in lowered.replace("-", " ").split()):
        return True
    return False


def match_unique(candidates: list[dict[str, Any]], query: str, keys: tuple[str, ...] = ("name",)) -> dict[str, Any] | None:
    if not candidates:
        return None

    normalized = query.strip().lower()
    exact = [
        candidate
        for candidate in candidates
        if any(str(candidate.get(key, "")).lower() == normalized for key in keys)
    ]
    if len(exact) == 1:
        return exact[0]

    tokens = _tokens(query)
    if tokens:
        if len(candidates) == 1:
            single = candidates[0]
            if any(
                any(_token_matches(str(single.get(key, "")), token) for key in keys)
                for token in tokens
            ):
                return single
            return None
        matching = [
            candidate
            for candidate in candidates
            if all(
                any(_token_matches(str(candidate.get(key, "")), token) for key in keys)
                for token in tokens
            )
        ]
        if len(matching) == 1:
            return matching[0]
    return None


def describe_candidates(candidates: list[dict[str, Any]], label: str = "match") -> str:
    names = [str(candidate.get("name") or candidate.get("product_name") or "?") for candidate in candidates[:5]]
    return f"Multiple {label}es match: {', '.join(names)}. Which one did you mean?"
