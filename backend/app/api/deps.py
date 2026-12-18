"""Route dependencies: bearer auth and owner-only guards."""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.agents.container import AgentContainer
from app.agents.runtime import AgentRuntime
from app.core.errors import AuthError, DomainError
from app.core.permissions import require_owner
from app.core.security import decode_token
from app.db.session import get_db
from app.llm.factory import get_default_gateway
from app.llm.gateway import LLMGateway
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False, description="JWT access token from /auth/login")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise AuthError("Authentication required", code="missing_token")
    payload = decode_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AuthError("Invalid authentication token") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthError("Account is not active", code="inactive_user")
    if user.shop_id is None:
        raise AuthError("Account is not linked to a shop", code="no_shop")
    return user


def get_owner(user: User = Depends(get_current_user)) -> User:
    require_owner(user.role, action="perform this action")
    return user


def get_llm_gateway() -> LLMGateway:
    """FastAPI dependency so tests can inject a gateway with mock transports."""
    return get_default_gateway()


def get_agent_container(request: Request) -> AgentContainer:
    container = getattr(request.app.state, "agents", None)
    if container is None or container.runtime is None:
        raise DomainError(
            "The AI assistant is not available", code="agent_unavailable", status_code=503
        )
    return container


def get_agent_runtime(container: AgentContainer = Depends(get_agent_container)) -> AgentRuntime:
    assert container.runtime is not None
    return container.runtime
