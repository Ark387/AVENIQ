"""Scoped read models for the AI interaction API.

Every query starts from the authenticated user: conversations are strictly
per-user (same shop is not enough), while approvals are shop-wide for owners
and restricted to the requester for staff. Nothing here mutates state.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents import approvals as approval_service
from app.core.errors import NotFoundError
from app.models import (
    AgentEvent,
    AgentRun,
    Approval,
    ApprovalStatus,
    Conversation,
    Message,
    User,
    UserRole,
)

PREVIEW_CHARS = 160

# Only these persisted run errors are ever surfaced. Anything else (exception
# text, provider detail) becomes a stable generic code.
SAFE_ERROR_CODES = {
    "agent_runtime_error",
    "agent_runtime_interrupted",
    "manager_unavailable",
    "approval_stale",
    "approval_failed",
}


def safe_error_code(raw: str | None) -> str | None:
    if not raw:
        return None
    if raw in SAFE_ERROR_CODES:
        return raw
    return "agent_runtime_error"


def normalize_result(raw: str | None) -> str | None:
    if not raw:
        return None
    if raw == "EXECUTING":
        return "EXECUTING"
    if raw.startswith("STALE"):
        return "STALE"
    if raw.startswith("FAILED"):
        return "FAILED"
    return "EXECUTED"


# ------------------------------------------------------------------ lookups
def conversation_for_user(db: Session, *, user: User, conversation_id: int) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if (
        conversation is None
        or conversation.user_id != user.id
        or conversation.shop_id != user.shop_id
    ):
        raise NotFoundError("Conversation not found", code="conversation_not_found")
    return conversation


def run_for_user(db: Session, *, user: User, run_id: int) -> AgentRun:
    run = db.get(AgentRun, run_id)
    conversation = db.get(Conversation, run.conversation_id) if run is not None else None
    if (
        run is None
        or conversation is None
        or conversation.user_id != user.id
        or conversation.shop_id != user.shop_id
    ):
        raise NotFoundError("Agent run not found", code="run_not_found")
    return run


def approval_for_user(db: Session, *, user: User, approval_id: int) -> Approval:
    approval = db.get(Approval, approval_id)
    if approval is None or approval.shop_id != user.shop_id:
        raise NotFoundError("Approval not found", code="approval_not_found")
    if user.role != UserRole.OWNER and approval.user_id != user.id:
        # Staff cannot see another user's approval requests; hide existence.
        raise NotFoundError("Approval not found", code="approval_not_found")
    return approval


# --------------------------------------------------------------- serializers
def message_payload(message: Message) -> dict[str, Any]:
    try:
        raw = json.loads(message.metadata_json or "{}")
    except ValueError:
        raw = {}
    metadata = raw if isinstance(raw, dict) else {}
    # Allow-list: never echo arbitrary stored payloads.
    safe = {key: metadata[key] for key in ("run_id", "approval_id") if key in metadata}
    return {
        "id": message.id,
        "sender": message.sender,
        "content": message.content,
        "metadata": safe,
        "created_at": message.created_at,
    }


def _message_stats(db: Session, conversation_ids: list[int]) -> dict[int, tuple[int, Message | None]]:
    if not conversation_ids:
        return {}
    counts = dict(
        db.execute(
            select(Message.conversation_id, func.count(Message.id))
            .where(Message.conversation_id.in_(conversation_ids))
            .group_by(Message.conversation_id)
        ).all()
    )
    last_ids = db.scalars(
        select(func.max(Message.id))
        .where(Message.conversation_id.in_(conversation_ids))
        .group_by(Message.conversation_id)
    ).all()
    last_by_conversation: dict[int, Message] = {}
    if last_ids:
        for message in db.scalars(select(Message).where(Message.id.in_(list(last_ids)))):
            last_by_conversation[message.conversation_id] = message
    return {
        conversation_id: (int(counts.get(conversation_id, 0)), last_by_conversation.get(conversation_id))
        for conversation_id in conversation_ids
    }


def conversation_payload(
    db: Session, conversation: Conversation, stats: tuple[int, Message | None] | None = None
) -> dict[str, Any]:
    count, last = stats or _message_stats(db, [conversation.id])[conversation.id]
    preview = None
    last_at = None
    if last is not None:
        text = (last.content or "").strip()
        preview = text if len(text) <= PREVIEW_CHARS else text[: PREVIEW_CHARS - 1].rstrip() + "…"
        last_at = last.created_at
    return {
        "conversation_id": conversation.id,
        "title": conversation.title,
        "message_count": count,
        "last_message_preview": preview,
        "last_message_at": last_at,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
    }


def list_conversations(
    db: Session, *, user: User, limit: int, offset: int
) -> tuple[list[dict[str, Any]], int]:
    scope = (Conversation.user_id == user.id) & (Conversation.shop_id == user.shop_id)
    total = int(db.scalar(select(func.count(Conversation.id)).where(scope)) or 0)
    conversations = list(
        db.scalars(
            select(Conversation)
            .where(scope)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    stats = _message_stats(db, [conversation.id for conversation in conversations])
    return [conversation_payload(db, item, stats[item.id]) for item in conversations], total


def list_messages(
    db: Session, *, conversation: Conversation, limit: int, before_id: int | None
) -> tuple[list[dict[str, Any]], bool]:
    query = select(Message).where(Message.conversation_id == conversation.id)
    if before_id is not None:
        query = query.where(Message.id < before_id)
    rows = list(db.scalars(query.order_by(Message.id.desc()).limit(limit + 1)))
    has_more = len(rows) > limit
    rows = list(reversed(rows[:limit]))
    return [message_payload(row) for row in rows], has_more


def _latest_approval_for_run(db: Session, *, run_id: int) -> Approval | None:
    return db.scalar(
        select(Approval).where(Approval.agent_run_id == run_id).order_by(Approval.id.desc()).limit(1)
    )


def approval_payload(db: Session, approval: Approval) -> dict[str, Any]:
    data = approval_service.approval_payload(approval)
    display = data.get("display")
    if not isinstance(display, dict):
        display = {}

    requester = db.get(User, approval.user_id)
    decider = db.get(User, approval.decision_by) if approval.decision_by else None
    run = db.get(AgentRun, approval.agent_run_id) if approval.agent_run_id else None

    return {
        "approval_id": approval.id,
        "action_type": approval.action_type,
        "status": approval.status.value,
        "summary": data.get("summary"),
        "display": display,
        "requested_by": {
            "user_id": approval.user_id,
            "name": requester.name if requester else "Unknown user",
        },
        "decision_by": (
            {"user_id": decider.id, "name": decider.name} if decider is not None else None
        ),
        "requested_at": approval.created_at,
        "decided_at": approval.decision_at,
        "result": normalize_result(approval.result_summary),
        "conversation_id": run.conversation_id if run is not None else None,
        "run_id": run.id if run is not None else None,
    }


def run_payload(db: Session, run: AgentRun) -> dict[str, Any]:
    approval = _latest_approval_for_run(db, run_id=run.id)
    agents = [name for name in (run.selected_agent or "").split(",") if name]
    return {
        "run_id": run.id,
        "conversation_id": run.conversation_id,
        "status": run.status.value,
        "detected_intent": run.detected_intent,
        "agents": agents,
        "provider": run.provider,
        "approval_id": approval.id if approval is not None else None,
        "final_response": run.final_response,
        "error_code": safe_error_code(run.error),
        "started_at": run.started_at,
        "completed_at": run.completed_at,
    }


def terminal_turn_payload(db: Session, run: AgentRun) -> dict[str, Any]:
    """AgentTurnOut-shaped payload built from persisted run state (for SSE)."""
    approval = _latest_approval_for_run(db, run_id=run.id)
    agents = [name for name in (run.selected_agent or "").split(",") if name]
    return {
        "conversation_id": run.conversation_id,
        "run_id": run.id,
        "status": run.status.value,
        "response": run.final_response or "No response was recorded for this request.",
        "intent": run.detected_intent,
        "agents": agents,
        "provider": run.provider,
        "approval_id": approval.id if approval is not None else None,
        "error_code": safe_error_code(run.error),
        "started_at": run.started_at,
        "completed_at": run.completed_at,
    }


def turn_payload(session_factory, result) -> dict[str, Any]:
    """Safe API payload for a completed/queued turn, read in a fresh session."""
    with session_factory() as db:
        run = db.get(AgentRun, result.run_id)
        started_at = run.started_at if run is not None else result.started_at
        completed_at = run.completed_at if run is not None else result.completed_at
        stored_error = safe_error_code(run.error) if run is not None else None
    return {
        "conversation_id": result.conversation_id,
        "run_id": result.run_id,
        "status": result.status,
        "response": result.response,
        "intent": result.intent,
        "agents": list(result.agents or []),
        "provider": result.provider,
        "approval_id": result.approval_id,
        "error_code": safe_error_code(result.error) or stored_error,
        "started_at": started_at,
        "completed_at": completed_at,
    }


def latest_run_for_conversation(db: Session, *, conversation_id: int) -> AgentRun | None:
    return db.scalar(
        select(AgentRun)
        .where(AgentRun.conversation_id == conversation_id)
        .order_by(AgentRun.id.desc())
        .limit(1)
    )


def pending_approval_for_conversation(db: Session, *, conversation_id: int) -> Approval | None:
    return db.scalar(
        select(Approval)
        .join(AgentRun, AgentRun.id == Approval.agent_run_id)
        .where(
            AgentRun.conversation_id == conversation_id,
            Approval.status == ApprovalStatus.PENDING,
        )
        .order_by(Approval.id.desc())
        .limit(1)
    )


def list_events(
    db: Session, *, run: AgentRun, after_id: int, limit: int
) -> tuple[list[dict[str, Any]], bool]:
    rows = list(
        db.scalars(
            select(AgentEvent)
            .where(AgentEvent.agent_run_id == run.id, AgentEvent.id > after_id)
            .order_by(AgentEvent.id.asc())
            .limit(limit + 1)
        )
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    return [
        {
            "id": row.id,
            "agent_name": row.agent_name,
            "event_type": row.event_type,
            "tool_name": row.tool_name,
            "status": row.status,
            "summary": row.summary,
            "created_at": row.created_at,
        }
        for row in rows
    ], has_more


def list_approvals(
    db: Session,
    *,
    user: User,
    status: ApprovalStatus | None,
    limit: int,
    offset: int,
) -> tuple[list[dict[str, Any]], int]:
    filters = [Approval.shop_id == user.shop_id]
    if user.role != UserRole.OWNER:
        filters.append(Approval.user_id == user.id)
    if status is not None:
        filters.append(Approval.status == status)

    total = int(db.scalar(select(func.count(Approval.id)).where(*filters)) or 0)
    rows = list(
        db.scalars(
            select(Approval)
            .where(*filters)
            .order_by(Approval.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return [approval_payload(db, row) for row in rows], total
