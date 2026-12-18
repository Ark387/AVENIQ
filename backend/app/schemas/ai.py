"""AI interaction API schemas.

These models are the contract for the React frontend. They never contain
prompts, model keys, provider requests or chain-of-thought: only persisted
business facts and safe activity summaries.
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.enums import SenderType
from app.schemas.common import APIModel


class RunStatus(str, enum.Enum):
    RUNNING = "RUNNING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ApprovalResult(str, enum.Enum):
    EXECUTED = "EXECUTED"
    STALE = "STALE"
    FAILED = "FAILED"
    EXECUTING = "EXECUTING"


# ------------------------------------------------------------------ chat input
class ChatMessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=80)


class ApprovalDecisionIn(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]


# ----------------------------------------------------------------- turn output
class AgentTurnOut(BaseModel):
    conversation_id: int
    run_id: int
    status: RunStatus
    response: str
    intent: str | None = None
    agents: list[str] = Field(default_factory=list)
    provider: str | None = None
    approval_id: int | None = None
    error_code: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class AgentTurnAcceptedOut(BaseModel):
    conversation_id: int
    run_id: int
    status: RunStatus
    created_at: datetime
    stream_url: str
    events_url: str
    run_url: str


# --------------------------------------------------------------- conversations
class ConversationOut(BaseModel):
    conversation_id: int
    title: str
    message_count: int
    last_message_preview: str | None = None
    last_message_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ConversationListOut(BaseModel):
    items: list[ConversationOut]
    total: int


class ConversationDetailOut(ConversationOut):
    latest_run: AgentRunOut | None = None
    pending_approval: ApprovalOut | None = None


class AIMessageOut(BaseModel):
    id: int
    sender: SenderType
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class MessageListOut(BaseModel):
    conversation_id: int
    items: list[AIMessageOut]
    has_more: bool


# ----------------------------------------------------------------------- runs
class AgentRunOut(BaseModel):
    run_id: int
    conversation_id: int
    status: RunStatus
    detected_intent: str | None = None
    agents: list[str] = Field(default_factory=list)
    provider: str | None = None
    approval_id: int | None = None
    final_response: str | None = None
    error_code: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class AgentEventOut(APIModel):
    id: int
    agent_name: str
    event_type: str
    tool_name: str | None = None
    status: str
    summary: str | None = None
    created_at: datetime


class AgentEventListOut(BaseModel):
    run_id: int
    items: list[AgentEventOut]
    next_after_id: int
    has_more: bool
    run_status: RunStatus


# ------------------------------------------------------------------ approvals
class UserRef(BaseModel):
    user_id: int
    name: str


class ApprovalOut(BaseModel):
    approval_id: int
    action_type: str
    status: str
    summary: str | None = None
    display: dict[str, Any] = Field(default_factory=dict)
    requested_by: UserRef
    decision_by: UserRef | None = None
    requested_at: datetime
    decided_at: datetime | None = None
    result: ApprovalResult | None = None
    conversation_id: int | None = None
    run_id: int | None = None


class ApprovalListOut(BaseModel):
    items: list[ApprovalOut]
    total: int


# Forward references resolved once every model above exists.
ConversationDetailOut.model_rebuild()
