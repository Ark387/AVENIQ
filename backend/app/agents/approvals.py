"""Approval state machine.

The approvals table is the source of truth. Decisions and execution claims are
atomic conditional updates, so a double click or a repeated resume cannot
execute the same action twice.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, PermissionDenied
from app.core.permissions import require_owner
from app.db.base import utcnow
from app.models import Approval, ApprovalStatus, User


def create(
    db: Session,
    *,
    user: User,
    agent_run_id: int,
    action_type: str,
    payload: dict[str, Any],
    summary: str,
) -> Approval:
    payload.setdefault("summary", summary)
    approval = Approval(
        shop_id=user.shop_id,
        user_id=user.id,
        agent_run_id=agent_run_id,
        action_type=action_type,
        payload_json=json.dumps(payload, default=str),
        status=ApprovalStatus.PENDING,
        result_summary=None,
    )
    db.add(approval)
    db.flush()
    db.commit()
    db.refresh(approval)
    return approval


def get_for_shop(db: Session, *, shop_id: int, approval_id: int) -> Approval:
    approval = db.get(Approval, approval_id)
    if approval is None or approval.shop_id != shop_id:
        raise NotFoundError("Approval not found", code="approval_not_found")
    return approval


def decide(db: Session, *, user: User, approval_id: int, decision: str) -> tuple[Approval, bool]:
    """Atomically record an owner decision. Returns (row, changed)."""
    require_owner(user.role, action="approve sensitive actions")
    approval = get_for_shop(db, shop_id=user.shop_id, approval_id=approval_id)

    if decision not in {"APPROVED", "REJECTED"}:
        raise ConflictError("Decision must be APPROVED or REJECTED", code="invalid_decision")
    if approval.status != ApprovalStatus.PENDING:
        return approval, False

    result = db.execute(
        update(Approval)
        .where(Approval.id == approval_id, Approval.status == ApprovalStatus.PENDING)
        .values(
            status=ApprovalStatus(decision),
            decision_by=user.id,
            decision_at=utcnow(),
        )
    )
    db.commit()
    db.refresh(approval)
    return approval, result.rowcount == 1


def claim_execution(db: Session, *, approval_id: int) -> bool:
    """Atomically claim an approved approval for execution exactly once."""
    result = db.execute(
        update(Approval)
        .where(
            Approval.id == approval_id,
            Approval.status == ApprovalStatus.APPROVED,
            Approval.result_summary.is_(None),
        )
        .values(result_summary="EXECUTING")
    )
    db.commit()
    return result.rowcount == 1


def finish_execution(db: Session, *, approval_id: int, summary: str) -> None:
    db.execute(
        update(Approval)
        .where(Approval.id == approval_id)
        .values(result_summary=summary[:1000])
    )
    db.commit()


def pending_for_run(db: Session, *, shop_id: int, run_id: int) -> Approval | None:
    return db.scalar(
        select(Approval)
        .where(Approval.shop_id == shop_id, Approval.agent_run_id == run_id)
        .order_by(Approval.id.desc())
        .limit(1)
    )


def latest_for_run(db: Session, *, shop_id: int, run_id: int) -> Approval | None:
    return pending_for_run(db, shop_id=shop_id, run_id=run_id)


def approval_payload(approval: Approval) -> dict[str, Any]:
    try:
        payload = json.loads(approval.payload_json)
    except ValueError:  # pragma: no cover - defensive
        payload = {}
    return payload if isinstance(payload, dict) else {}


def as_dict(approval: Approval) -> dict[str, Any]:
    payload = approval_payload(approval)
    return {
        "approval_id": approval.id,
        "action_type": approval.action_type,
        "status": approval.status.value,
        "summary": payload.get("summary"),
        "display": payload.get("display", {}),
        "requested_by": approval.user_id,
        "decision_by": approval.decision_by,
        "result_summary": approval.result_summary,
    }


def ensure_decider(db: Session, approval: Approval, user: User) -> User:
    """The approving owner, re-loaded and shop-checked, is the executing actor."""
    decider = db.get(User, approval.decision_by) if approval.decision_by else None
    if decider is None or not decider.is_active:
        raise PermissionDenied("The approving owner is no longer active", code="decider_inactive")
    if decider.shop_id != approval.shop_id:
        raise PermissionDenied("Approval does not belong to this shop", code="shop_mismatch")
    return decider
