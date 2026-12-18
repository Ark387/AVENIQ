"""Approval API: owner decisions resume the graph exactly once.

Visibility: owners see every approval in their shop; staff see only requests
they created. Only owners may decide. The runtime re-checks the shop, approver,
fingerprint and atomic claim before any business service runs.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import get_agent_runtime, get_current_user
from app.db.session import get_db
from app.models import ApprovalStatus, User
from app.schemas.ai import (
    AgentTurnOut,
    ApprovalDecisionIn,
    ApprovalListOut,
    ApprovalOut,
)
from app.services import ai_read

router = APIRouter(prefix="/ai/approvals", tags=["ai"])


@router.get("", response_model=ApprovalListOut)
def list_approvals(
    status: ApprovalStatus | None = Query(default=ApprovalStatus.PENDING),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalListOut:
    items, total = ai_read.list_approvals(
        db, user=user, status=status, limit=limit, offset=offset
    )
    return ApprovalListOut(items=items, total=total)


@router.get("/{approval_id}", response_model=ApprovalOut)
def get_approval(
    approval_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    approval = ai_read.approval_for_user(db, user=user, approval_id=approval_id)
    return ApprovalOut.model_validate(ai_read.approval_payload(db, approval))


@router.post("/{approval_id}/decision", response_model=AgentTurnOut)
def decide_approval(
    approval_id: int,
    payload: ApprovalDecisionIn,
    user: User = Depends(get_current_user),
    runtime: AgentRuntime = Depends(get_agent_runtime),
) -> AgentTurnOut:
    result = runtime.resume(
        user=user, approval_id=approval_id, decision=payload.decision
    )
    return AgentTurnOut.model_validate(
        ai_read.turn_payload(runtime.session_factory, result)
    )
