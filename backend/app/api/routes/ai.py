"""AI interaction API: chat, conversations, runs, events and approvals.

Routes only validate, authorize and delegate. Graph execution stays inside
``AgentRuntime`` (through the single-worker executor), and every lookup is
scoped to the authenticated user.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agents import stream as event_stream
from app.agents.container import AgentContainer
from app.agents.runtime import AgentRuntime
from app.api.deps import get_agent_container, get_agent_runtime, get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.ai import (
    AgentEventListOut,
    AgentRunOut,
    AgentTurnAcceptedOut,
    AgentTurnOut,
    ChatMessageIn,
    ConversationDetailOut,
    ConversationListOut,
    MessageListOut,
)
from app.services import ai_read

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post(
    "/chat",
    response_model=AgentTurnOut | AgentTurnAcceptedOut,
    responses={202: {"model": AgentTurnAcceptedOut, "description": "Turn queued"}},
)
def send_chat_message(
    payload: ChatMessageIn,
    response: Response,
    wait: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    runtime: AgentRuntime = Depends(get_agent_runtime),
) -> AgentTurnOut | AgentTurnAcceptedOut:
    """Submit a message.

    Default (202): persist the run, queue it on the single-worker executor and
    return the run id so the client can stream events. ``?wait=true`` queues on
    the same executor and waits for the result.
    """
    if payload.conversation_id is not None:
        # Return 404 before the runtime sees a foreign conversation id.
        ai_read.conversation_for_user(
            db, user=user, conversation_id=payload.conversation_id
        )

    if wait:
        result = runtime.start_turn(
            user=user,
            message=payload.message,
            conversation_id=payload.conversation_id,
            idempotency_key=payload.idempotency_key,
        )
        return AgentTurnOut.model_validate(
            ai_read.turn_payload(runtime.session_factory, result)
        )

    plan = runtime.submit_turn(
        user=user,
        message=payload.message,
        conversation_id=payload.conversation_id,
        idempotency_key=payload.idempotency_key,
    )
    if plan.replay is not None:
        # Duplicate submission: same run, same eventual response, no new work.
        return AgentTurnOut.model_validate(
            ai_read.turn_payload(runtime.session_factory, plan.replay)
        )

    response.status_code = 202
    base = f"/api/v1/ai/runs/{plan.run_id}"
    return AgentTurnAcceptedOut(
        conversation_id=plan.conversation_id,
        run_id=plan.run_id,
        status=plan.status,
        created_at=plan.started_at,
        stream_url=f"{base}/events/stream",
        events_url=f"{base}/events",
        run_url=base,
    )


@router.get("/conversations", response_model=ConversationListOut)
def list_conversations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationListOut:
    items, total = ai_read.list_conversations(db, user=user, limit=limit, offset=offset)
    return ConversationListOut(items=items, total=total)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailOut:
    conversation = ai_read.conversation_for_user(db, user=user, conversation_id=conversation_id)
    payload = ai_read.conversation_payload(db, conversation)

    latest_run = ai_read.latest_run_for_conversation(db, conversation_id=conversation.id)
    pending = ai_read.pending_approval_for_conversation(db, conversation_id=conversation.id)
    payload["latest_run"] = ai_read.run_payload(db, latest_run) if latest_run else None
    payload["pending_approval"] = ai_read.approval_payload(db, pending) if pending else None
    return ConversationDetailOut.model_validate(payload)


@router.get("/conversations/{conversation_id}/messages", response_model=MessageListOut)
def list_messages(
    conversation_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    before_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageListOut:
    conversation = ai_read.conversation_for_user(db, user=user, conversation_id=conversation_id)
    items, has_more = ai_read.list_messages(
        db, conversation=conversation, limit=limit, before_id=before_id
    )
    return MessageListOut(conversation_id=conversation.id, items=items, has_more=has_more)


@router.get("/runs/{run_id}", response_model=AgentRunOut)
def get_run(
    run_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentRunOut:
    run = ai_read.run_for_user(db, user=user, run_id=run_id)
    return AgentRunOut.model_validate(ai_read.run_payload(db, run))


@router.get("/runs/{run_id}/events/stream")
def stream_run_events(
    run_id: int,
    request: Request,
    after_id: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    container: AgentContainer = Depends(get_agent_container),
) -> StreamingResponse:
    """Live event stream. Ownership is checked before any bytes are written."""
    run = ai_read.run_for_user(db, user=user, run_id=run_id)

    cursor = after_id
    header = (request.headers.get("last-event-id") or "").strip()
    if header.isdigit():
        cursor = max(cursor, int(header))

    settings = container.settings
    generator = event_stream.run_event_stream(
        container.session_factory,
        run_id=run.id,
        after_id=cursor,
        poll_seconds=settings.agent_sse_poll_seconds,
        timeout_seconds=settings.agent_sse_timeout_seconds,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/runs/{run_id}/events", response_model=AgentEventListOut)
def list_run_events(
    run_id: int,
    after_id: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentEventListOut:
    run = ai_read.run_for_user(db, user=user, run_id=run_id)
    items, has_more = ai_read.list_events(db, run=run, after_id=after_id, limit=limit)
    next_after_id = items[-1]["id"] if items else after_id
    return AgentEventListOut(
        run_id=run.id,
        items=items,
        next_after_id=next_after_id,
        has_more=has_more,
        run_status=run.status.value,
    )
