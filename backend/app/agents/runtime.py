"""Turn runtime.

The runtime owns conversation/run persistence, invokes the compiled graph and
turns interrupts into WAITING_APPROVAL runs. Resuming never trusts the resume
payload: the approval row is re-read and re-validated, and the graph's execute
node re-checks everything again.

Every graph invocation is submitted to the shared single-worker ``AgentExecutor``
so chat turns and approval resumes cannot overlap. A turn is split into
``begin_turn`` (validation, dedupe, run/message persistence) and
``execute_turn`` (graph invocation and result persistence) so the API can return
a run id before execution finishes.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from langchain_core.messages import HumanMessage
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents import approvals as approval_service
from app.agents import events
from app.agents.executor import AgentExecutor
from app.agents.guardrails import MAX_INPUT_CHARS, RECURSION_LIMIT
from app.agents.state import GRAPH_VERSION
from app.core.errors import ConflictError, PermissionDenied, ValidationError
from app.db.base import utcnow
from app.models import (
    AgentRun,
    AgentRunStatus,
    ApprovalStatus,
    Conversation,
    Message,
    SenderType,
    User,
)

INTERRUPTED_RESPONSE = (
    "AVENIQ restarted before this request finished. Nothing was retried automatically; "
    "check the affected records before submitting again."
)


@dataclass
class TurnResult:
    conversation_id: int
    run_id: int
    status: str
    response: str
    intent: str | None = None
    agents: list[str] | None = None
    approval_id: int | None = None
    provider: str | None = None
    error: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


@dataclass
class TurnPlan:
    """A persisted turn that may or may not still need graph execution."""

    conversation_id: int
    run_id: int
    thread_id: str
    started_at: datetime
    status: str
    state: dict[str, Any] | None = None
    replay: TurnResult | None = None


class AgentRuntime:
    def __init__(
        self,
        *,
        graph,
        session_factory: Callable[[], Session],
        settings,
        executor: AgentExecutor | None = None,
    ) -> None:
        self.graph = graph
        self.session_factory = session_factory
        self.settings = settings
        self.executor = executor or AgentExecutor()

    # ------------------------------------------------------------------ turns
    def begin_turn(
        self,
        *,
        user: User,
        message: str,
        conversation_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> TurnPlan:
        """Validate and persist a turn without invoking the graph."""
        text = (message or "").strip()
        if not text:
            raise ValidationError("Message cannot be empty", code="empty_message")
        if len(text) > MAX_INPUT_CHARS:
            raise ValidationError(
                f"Message is longer than {MAX_INPUT_CHARS} characters", code="message_too_long"
            )

        with self.session_factory() as db:
            self._ensure_user(db, user)
            conversation = self._conversation(db, user=user, conversation_id=conversation_id)
            if idempotency_key:
                existing = db.scalar(
                    select(AgentRun).where(
                        AgentRun.conversation_id == conversation.id,
                        AgentRun.idempotency_key == idempotency_key,
                    )
                )
                if existing is not None:
                    return self._replay_plan(db, conversation, existing)

            previous = list(
                db.scalars(
                    select(Message)
                    .where(Message.conversation_id == conversation.id)
                    .order_by(Message.id.desc())
                    .limit(8)
                )
            )
            history: list[dict[str, str]] = [
                {
                    "role": "user" if item.sender == SenderType.USER else "assistant",
                    "content": (item.content or "")[:400],
                }
                for item in reversed(previous)
            ]

            run = AgentRun(
                conversation_id=conversation.id,
                user_id=user.id,
                status=AgentRunStatus.RUNNING,
                idempotency_key=idempotency_key,
            )
            db.add(run)
            db.add(
                Message(
                    conversation_id=conversation.id,
                    sender=SenderType.USER,
                    content=text,
                    metadata_json=json.dumps({"run_id": None}),
                )
            )
            try:
                db.commit()
            except IntegrityError:
                # A concurrent duplicate won the unique (conversation, key) race.
                db.rollback()
                existing = db.scalar(
                    select(AgentRun).where(
                        AgentRun.conversation_id == conversation.id,
                        AgentRun.idempotency_key == idempotency_key,
                    )
                )
                if existing is None:
                    raise
                return self._replay_plan(db, conversation, existing)

            db.refresh(run)
            thread_id = conversation.thread_id
            if conversation.title == "New conversation":
                conversation.title = text[:80]
                db.commit()

            conversation_pk = conversation.id
            run_id = run.id
            started_at = run.started_at

        events.record(
            self.session_factory,
            agent_run_id=run_id,
            agent_name="runtime",
            event_type="TURN_STARTED",
            summary=f"{len(text)} characters",
        )

        state = {
            "user_id": user.id,
            "shop_id": user.shop_id,
            "user_role": user.role.value,
            "conversation_id": conversation_pk,
            "thread_id": thread_id,
            "agent_run_id": run_id,
            "graph_version": GRAPH_VERSION,
            "user_message": text,
            "messages": [HumanMessage(content=text)],
            "history": history,
            "specialist_results": [],
        }
        return TurnPlan(
            conversation_id=conversation_pk,
            run_id=run_id,
            thread_id=thread_id,
            started_at=started_at,
            status=AgentRunStatus.RUNNING.value,
            state=state,
        )

    def execute_turn(self, plan: TurnPlan) -> TurnResult:
        """Run the graph for a persisted plan. Must run inside the executor."""
        if plan.replay is not None:
            return plan.replay
        assert plan.state is not None
        try:
            result = self.graph.invoke(plan.state, self._config(plan.thread_id))
        except Exception:  # noqa: BLE001 - a failed turn must be recorded, not leaked
            return self._fail_turn(
                plan.conversation_id, plan.run_id, "The assistant could not complete this request."
            )
        return self._persist_result(plan.conversation_id, plan.run_id, plan.thread_id, result)

    def start_turn(
        self,
        *,
        user: User,
        message: str,
        conversation_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> TurnResult:
        """Enqueue a turn and wait for its result (used by ``?wait=true`` and tests)."""
        plan = self._begin_reserved(
            user=user,
            message=message,
            conversation_id=conversation_id,
            idempotency_key=idempotency_key,
        )
        if plan.replay is not None:
            self.executor.release()
            return plan.replay
        return self.executor.run_reserved(lambda: self.execute_turn(plan))

    def submit_turn(
        self,
        *,
        user: User,
        message: str,
        conversation_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> TurnPlan:
        """Persist a turn and queue it; returns immediately with the run id."""
        plan = self._begin_reserved(
            user=user,
            message=message,
            conversation_id=conversation_id,
            idempotency_key=idempotency_key,
        )
        if plan.replay is not None:
            self.executor.release()
            return plan
        try:
            self.executor.submit_reserved(lambda: self.execute_turn(plan))
        except Exception:
            # Capacity/closed checks happen before begin; this only guards a
            # pool that died between reservation and submission.
            self._fail_turn(
                plan.conversation_id,
                plan.run_id,
                "The assistant could not start this request.",
            )
            raise
        return plan

    def _begin_reserved(self, **kwargs: Any) -> TurnPlan:
        self.executor.acquire()
        try:
            return self.begin_turn(**kwargs)
        except BaseException:
            self.executor.release()
            raise

    def resume(
        self,
        *,
        user: User,
        approval_id: int,
        decision: str | None = None,
        note: str | None = None,
    ) -> TurnResult:
        """Serialized approval resume; never executes the graph on the caller thread."""
        return self.executor.run(lambda: self._resume(user, approval_id, decision, note))

    def _resume(
        self,
        user: User,
        approval_id: int,
        decision: str | None,
        note: str | None,
    ) -> TurnResult:
        with self.session_factory() as db:
            self._ensure_user(db, user)
            approval = approval_service.get_for_shop(
                db, shop_id=user.shop_id, approval_id=approval_id
            )
            if decision is not None:
                approval, _changed = approval_service.decide(
                    db, user=user, approval_id=approval_id, decision=decision
                )
            approval = approval_service.get_for_shop(
                db, shop_id=user.shop_id, approval_id=approval_id
            )
            if approval.status == ApprovalStatus.PENDING:
                raise ConflictError(
                    "This approval is still waiting for an owner decision", code="approval_pending"
                )
            if approval.agent_run_id is None:
                raise ValidationError("Approval has no agent run to resume", code="approval_orphaned")
            run = db.get(AgentRun, approval.agent_run_id)
            if run is None:
                raise ValidationError("The originating run no longer exists", code="run_missing")
            conversation = db.get(Conversation, run.conversation_id)
            if conversation is None or conversation.shop_id != user.shop_id:
                raise PermissionDenied("Approval does not belong to this shop", code="shop_mismatch")

            # Already executed/attempted: never execute again, just report it.
            if approval.result_summary is not None:
                if approval.result_summary == "EXECUTING":
                    return TurnResult(
                        conversation_id=conversation.id,
                        run_id=run.id,
                        status=AgentRunStatus.WAITING_APPROVAL.value,
                        response="This approval is already being processed. No duplicate action was started.",
                        intent=run.detected_intent,
                        approval_id=approval.id,
                    )
                return TurnResult(
                    conversation_id=conversation.id,
                    run_id=run.id,
                    status=run.status.value,
                    response=_existing_outcome(approval.result_summary),
                    intent=run.detected_intent,
                    agents=[run.selected_agent] if run.selected_agent else [],
                    approval_id=approval.id,
                    provider=run.provider,
                )

            thread_id = conversation.thread_id
            conversation_pk = conversation.id
            run_id = run.id

        events.record(
            self.session_factory,
            agent_run_id=run_id,
            agent_name="runtime",
            event_type="TURN_RESUMED",
            summary=f"approval #{approval_id}",
        )

        try:
            result = self.graph.invoke(
                Command(resume={"approval_id": approval_id}),
                self._config(thread_id),
            )
        except Exception:  # noqa: BLE001
            return self._fail_turn(conversation_pk, run_id, "The assistant could not resume this request.")

        return self._persist_result(conversation_pk, run_id, thread_id, result)

    # --------------------------------------------------------------- recovery
    def recover_interrupted_runs(self) -> int:
        """Fail runs left RUNNING by an unclean shutdown. Never replay them."""
        with self.session_factory() as db:
            interrupted = list(
                db.scalars(select(AgentRun).where(AgentRun.status == AgentRunStatus.RUNNING))
            )
            recovered: list[tuple[int, int]] = []
            for run in interrupted:
                run.status = AgentRunStatus.FAILED
                run.error = "agent_runtime_interrupted"
                run.final_response = INTERRUPTED_RESPONSE
                run.completed_at = utcnow()
                recovered.append((run.conversation_id, run.id))
            if recovered:
                db.commit()

        for conversation_id, run_id in recovered:
            events.record(
                self.session_factory,
                agent_run_id=run_id,
                agent_name="runtime",
                event_type="RUN_INTERRUPTED",
                status="ERROR",
                summary="Interrupted by a process restart; not replayed",
            )
            self._store_assistant_message(conversation_id, run_id, INTERRUPTED_RESPONSE, None)
        return len(recovered)

    # --------------------------------------------------------------- internal
    def _config(self, thread_id: str) -> dict[str, Any]:
        return {
            "configurable": {"thread_id": thread_id},
            "recursion_limit": RECURSION_LIMIT,
        }

    def _persist_result(self, conversation_id: int, run_id: int, thread_id: str, result: dict[str, Any]) -> TurnResult:
        interrupted = bool(result.get("__interrupt__"))
        response = (result.get("final_response") or "").strip()
        approval_id = result.get("approval_id")
        agents = list(result.get("selected_agents") or [])
        error = result.get("error")

        if interrupted:
            status = AgentRunStatus.WAITING_APPROVAL
            if not response:
                response = "This action needs owner approval. Nothing has been changed yet."
        elif error or result.get("execution_status") == "FAILED":
            status = AgentRunStatus.FAILED
        else:
            status = AgentRunStatus.COMPLETED

        if not response:
            response = "I could not complete that request. No shop records were changed."

        events.update_run(
            self.session_factory,
            run_id,
            status=status,
            detected_intent=result.get("detected_intent"),
            selected_agent=",".join(agents) or None,
            provider=result.get("llm_provider"),
            final_response=response,
            error=error,
            completed=not interrupted,
        )
        self._store_assistant_message(conversation_id, run_id, response, approval_id)

        return TurnResult(
            conversation_id=conversation_id,
            run_id=run_id,
            status=status.value,
            response=response,
            intent=result.get("detected_intent"),
            agents=agents,
            approval_id=approval_id,
            provider=result.get("llm_provider"),
            error=error,
        )

    def _fail_turn(self, conversation_id: int, run_id: int, response: str) -> TurnResult:
        events.update_run(
            self.session_factory,
            run_id,
            status=AgentRunStatus.FAILED,
            final_response=response,
            error="agent_runtime_error",
            completed=True,
        )
        self._store_assistant_message(conversation_id, run_id, response, None)
        return TurnResult(
            conversation_id=conversation_id,
            run_id=run_id,
            status=AgentRunStatus.FAILED.value,
            response=response,
            error="agent_runtime_error",
        )

    def _store_assistant_message(
        self, conversation_id: int, run_id: int, response: str, approval_id: int | None
    ) -> None:
        metadata = {"run_id": run_id}
        if approval_id is not None:
            metadata["approval_id"] = approval_id
        with self.session_factory() as db:
            db.add(
                Message(
                    conversation_id=conversation_id,
                    sender=SenderType.ASSISTANT,
                    content=response,
                    metadata_json=json.dumps(metadata),
                )
            )
            db.commit()

    def _conversation(self, db: Session, *, user: User, conversation_id: int | None) -> Conversation:
        if conversation_id is None:
            conversation = Conversation(
                user_id=user.id,
                shop_id=user.shop_id,
                thread_id=f"conv-{uuid.uuid4().hex}",
                title="New conversation",
            )
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
            return conversation

        conversation = db.get(Conversation, conversation_id)
        if conversation is None or conversation.user_id != user.id or conversation.shop_id != user.shop_id:
            raise PermissionDenied("Conversation not found for this user", code="conversation_not_found")
        return conversation

    def _ensure_user(self, db: Session, user: User) -> User:
        current = db.get(User, user.id)
        if current is None or not current.is_active:
            raise PermissionDenied("Your session is no longer valid", code="inactive_user")
        if current.shop_id is None or current.shop_id != user.shop_id:
            raise PermissionDenied("Shop access denied", code="shop_mismatch")
        return current

    def _replay_plan(self, db: Session, conversation: Conversation, run: AgentRun) -> TurnPlan:
        return TurnPlan(
            conversation_id=conversation.id,
            run_id=run.id,
            thread_id=conversation.thread_id,
            started_at=run.started_at,
            status=run.status.value,
            replay=self._replay(db, run),
        )

    def _replay(self, db: Session, run: AgentRun) -> TurnResult:
        conversation = db.get(Conversation, run.conversation_id)
        approval = approval_service.latest_for_run(
            db, shop_id=conversation.shop_id, run_id=run.id
        )
        if run.status == AgentRunStatus.RUNNING:
            response = "This request is already being processed. No duplicate action was started."
        else:
            response = run.final_response or "This request was already submitted."
        return TurnResult(
            conversation_id=run.conversation_id,
            run_id=run.id,
            status=run.status.value,
            response=response,
            intent=run.detected_intent,
            agents=[run.selected_agent] if run.selected_agent else [],
            approval_id=approval.id if approval else None,
            provider=run.provider,
            started_at=run.started_at,
            completed_at=run.completed_at,
        )


def _existing_outcome(summary: str | None) -> str:
    if summary == "EXECUTED":
        return "This approval was already executed. No duplicate action was started."
    if summary and summary.startswith("STALE"):
        return "The underlying record changed after approval, so nothing was executed."
    return "This approval was already processed. No duplicate action was started."
