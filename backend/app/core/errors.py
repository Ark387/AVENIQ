"""Domain errors.

Services raise these instead of HTTPException so the business layer stays
framework-agnostic (and reusable from LangGraph tools in Phase 3). FastAPI
translates them into JSON responses in one place.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base class for expected, user-facing business errors."""

    status_code = 400
    code = "domain_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class AuthError(DomainError):
    status_code = 401
    code = "not_authenticated"


class PermissionDenied(DomainError):
    status_code = 403
    code = "permission_denied"


class NotFoundError(DomainError):
    status_code = 404
    code = "not_found"


class ConflictError(DomainError):
    """State conflict, duplicate idempotency key, insufficient stock, ..."""

    status_code = 409
    code = "conflict"


class ValidationError(DomainError):
    status_code = 422
    code = "invalid_request"


class RateLimitError(DomainError):
    """Bounded local queue is full; the caller should retry shortly."""

    status_code = 429
    code = "rate_limited"
