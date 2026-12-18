"""Tool registry.

Every invocation re-loads the authenticated user, checks the role and shop
scope, validates input with Pydantic and records an agent event. Handlers get
the verified session and context; they call Phase 1 services only.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.agents import events
from app.agents.guardrails import ToolBudgetExceeded
from app.core.errors import DomainError, PermissionDenied
from app.core.permissions import require_owner
from app.models import User
from app.tools.context import ToolContext
from app.tools.schemas import ToolOutcome

logger = logging.getLogger("aveniq.agents.tools")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[ToolContext, Session, BaseModel], ToolOutcome]
    requires_role: str = "staff"
    kind: str = "read"


REGISTRY: dict[str, ToolSpec] = {}


def tool(
    name: str,
    input_model: type[BaseModel],
    *,
    description: str,
    requires_role: str = "staff",
    kind: str = "read",
):
    def decorator(handler):
        REGISTRY[name] = ToolSpec(
            name=name,
            description=description,
            input_model=input_model,
            handler=handler,
            requires_role=requires_role,
            kind=kind,
        )
        return handler

    return decorator


def _verify_user(db: Session, ctx: ToolContext, spec: ToolSpec) -> User:
    user = db.get(User, ctx.user_id)
    if user is None or not user.is_active:
        raise PermissionDenied("Your session is no longer valid", code="inactive_user")
    if user.shop_id is None or user.shop_id != ctx.shop_id:
        raise PermissionDenied("Shop access denied", code="shop_mismatch")
    if spec.requires_role == "owner":
        require_owner(user.role, action=f"use {spec.name}")
    return user


def invoke(
    ctx: ToolContext,
    name: str,
    payload: dict[str, Any] | None = None,
    *,
    agent_name: str = "supervisor",
) -> ToolOutcome:
    spec = REGISTRY.get(name)
    if spec is None:
        return ToolOutcome.failure("unknown_tool", f"Unsupported tool: {name}")

    try:
        args = spec.input_model.model_validate(payload or {})
    except ValidationError as exc:
        return ToolOutcome.failure(
            "invalid_arguments", f"Invalid arguments for {name}: {exc.error_count()} problem(s)"
        )

    events.record(
        ctx.session_factory,
        agent_run_id=ctx.agent_run_id,
        agent_name=agent_name,
        event_type="TOOL_CALL",
        tool_name=name,
    )

    try:
        ctx.budget.consume()
        with ctx.session_factory() as db:
            _verify_user(db, ctx, spec)
            outcome = spec.handler(ctx, db, args)
    except ToolBudgetExceeded as exc:
        outcome = ToolOutcome.failure("tool_budget_exceeded", str(exc))
    except DomainError as exc:
        outcome = ToolOutcome.failure(exc.code, exc.message)
    except Exception:  # noqa: BLE001 - never leak internals to the user
        logger.exception("Tool %s failed", name)
        outcome = ToolOutcome.failure("internal_error", f"{name} could not complete")

    events.record(
        ctx.session_factory,
        agent_run_id=ctx.agent_run_id,
        agent_name=agent_name,
        event_type="TOOL_RESULT" if outcome.ok else "TOOL_ERROR",
        tool_name=name,
        status="OK" if outcome.ok else "ERROR",
        summary=outcome.summary[:400] if outcome.summary else None,
    )
    return outcome
