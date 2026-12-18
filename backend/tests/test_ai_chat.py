"""Chat submission, executor and recovery tests (Phase 4B)."""

from __future__ import annotations

import threading
import time
from decimal import Decimal

import pytest
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import func, select

from app.agents.context import AgentDeps
from app.agents.executor import AgentExecutor
from app.agents.graph import build_agent_graph
from app.agents.llm import build_agent_gateway
from app.agents.runtime import AgentRuntime
from app.core.config import Settings
from app.core.errors import RateLimitError
from app.models import (
    AgentEvent,
    AgentRun,
    AgentRunStatus,
    Conversation,
    LedgerEntry,
    LedgerSource,
    Message,
    Order,
    SenderType,
    User,
)
from app.services import khata as khata_service


def runtime_for(session_factory, *, executor: AgentExecutor | None = None) -> AgentRuntime:
    settings = Settings(llm_mode="mock")
    deps = AgentDeps(
        gateway=build_agent_gateway(settings),
        session_factory=session_factory,
        settings=settings,
    )
    graph = build_agent_graph(deps, MemorySaver())
    return AgentRuntime(
        graph=graph,
        session_factory=session_factory,
        settings=settings,
        executor=executor,
    )


def user_for(session_factory, user_id: int) -> User:
    with session_factory() as db:
        return db.get(User, user_id)


@pytest.fixture()
def credit(session_factory, demo):
    with session_factory() as db:
        owner = db.get(User, demo["owner_id"])
        khata_service.create_adjustment(
            db,
            user=owner,
            customer_id=demo["customer_id"],
            entry_type=khata_service.LedgerEntryType.DEBIT,
            amount=Decimal("5000.00"),
            reason="Opening balance",
        )


def wait_for_terminal(client, headers, run_id: int, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/ai/runs/{run_id}", headers=headers)
        assert response.status_code == 200
        body = response.json()
        if body["status"] != "RUNNING":
            return body
        time.sleep(0.05)
    raise AssertionError(f"run {run_id} did not finish in time")


def test_chat_requires_authentication(ai_client):
    response = ai_client.post("/api/v1/ai/chat", json={"message": "Hello"})
    assert response.status_code == 401


def test_chat_returns_run_id_and_completes(ai_client, demo):
    response = ai_client.post(
        "/api/v1/ai/chat",
        json={"message": "Hello there"},
        headers=demo["owner_headers"],
    )

    assert response.status_code == 202
    accepted = response.json()
    assert accepted["run_id"] > 0
    assert accepted["status"] == "RUNNING"
    assert accepted["stream_url"].endswith(f"/runs/{accepted['run_id']}/events/stream")

    run = wait_for_terminal(ai_client, demo["owner_headers"], accepted["run_id"])
    assert run["status"] == "COMPLETED"
    assert run["detected_intent"] == "UNKNOWN"

    detail = ai_client.get(
        f"/api/v1/ai/conversations/{accepted['conversation_id']}",
        headers=demo["owner_headers"],
    ).json()
    assert detail["latest_run"]["run_id"] == accepted["run_id"]
    assert detail["message_count"] == 2


def test_wait_mode_returns_the_turn(ai_client, demo):
    response = ai_client.post(
        "/api/v1/ai/chat?wait=true",
        json={"message": "Ali ko 1 blue shirt ka order bana do"},
        headers=demo["owner_headers"],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert body["intent"] == "ORDER"
    assert "Draft order" in body["response"]
    assert body["error_code"] is None


def test_payment_chat_returns_waiting_approval(ai_client, demo, credit):
    response = ai_client.post(
        "/api/v1/ai/chat?wait=true",
        json={"message": "Ali Raza ka 500 payment record karo"},
        headers=demo["owner_headers"],
    )

    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "WAITING_APPROVAL"
    assert body["approval_id"] is not None
    assert body["completed_at"] is None


def test_foreign_conversation_id_is_not_found(ai_client, demo, other_shop, session_factory):
    with session_factory() as db:
        conversation = Conversation(
            user_id=other_shop["owner_id"],
            shop_id=other_shop["shop_id"],
            thread_id="conv-foreign-chat-1",
            title="Foreign",
        )
        db.add(conversation)
        db.commit()
        conversation_id = conversation.id

    response = ai_client.post(
        "/api/v1/ai/chat",
        json={"message": "Hello", "conversation_id": conversation_id},
        headers=demo["owner_headers"],
    )

    assert response.status_code == 404
    assert response.json()["code"] == "conversation_not_found"


def test_duplicate_submission_returns_the_same_run(ai_client, demo):
    payload = {
        "message": "Ali ko 1 blue shirt ka order bana do",
        "idempotency_key": "turn-0001-api-duplicate",
    }

    first = ai_client.post("/api/v1/ai/chat", json=payload, headers=demo["owner_headers"])
    assert first.status_code == 202
    first_body = first.json()

    second = ai_client.post(
        "/api/v1/ai/chat",
        json={**payload, "conversation_id": first_body["conversation_id"]},
        headers=demo["owner_headers"],
    )
    assert second.status_code == 200
    assert second.json()["run_id"] == first_body["run_id"]

    wait_for_terminal(ai_client, demo["owner_headers"], first_body["run_id"])
    with ai_client.app.state.agents.session_factory() as db:
        assert db.scalar(select(func.count(Order.id))) == 1
        assert db.scalar(select(func.count(AgentRun.id))) == 1
        assert (
            db.scalar(
                select(func.count(Message.id)).where(Message.sender == SenderType.USER)
            )
            == 1
        )
        assert (
            db.scalar(
                select(func.count(Message.id)).where(Message.sender == SenderType.ASSISTANT)
            )
            == 1
        )


def test_concurrent_duplicate_begin_resolves_to_one_run(session_factory, demo):
    runtime = runtime_for(session_factory)
    owner = user_for(session_factory, demo["owner_id"])
    with session_factory() as db:
        conversation = Conversation(
            user_id=owner.id,
            shop_id=owner.shop_id,
            thread_id="conv-concurrent-1",
            title="Concurrent",
        )
        db.add(conversation)
        db.commit()
        conversation_id = conversation.id

    barrier = threading.Barrier(2)
    results: list = []
    errors: list[BaseException] = []

    def submit() -> None:
        try:
            barrier.wait(timeout=5)
            results.append(
                runtime.begin_turn(
                    user=owner,
                    message="Ali ko 1 blue shirt ka order bana do",
                    conversation_id=conversation_id,
                    idempotency_key="turn-concurrent-api-1",
                )
            )
        except BaseException as exc:  # pragma: no cover - failure detail
            errors.append(exc)

    threads = [threading.Thread(target=submit) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    runtime.executor.shutdown(wait=True)

    assert not errors
    assert len({plan.run_id for plan in results}) == 1
    with session_factory() as db:
        assert db.scalar(select(func.count(AgentRun.id))) == 1
        assert (
            db.scalar(
                select(func.count(Message.id)).where(Message.sender == SenderType.USER)
            )
            == 1
        )


def test_queue_limit_counts_running_and_queued(session_factory, demo):
    executor = AgentExecutor(max_pending=1)
    runtime = runtime_for(session_factory, executor=executor)
    owner = user_for(session_factory, demo["owner_id"])
    executor.acquire()  # occupy the only slot

    with pytest.raises(RateLimitError) as exc:
        runtime.submit_turn(user=owner, message="Hello there")

    assert exc.value.code == "run_queue_full"
    with session_factory() as db:
        assert db.scalar(select(func.count(AgentRun.id))) == 0
    executor.release()
    executor.shutdown(wait=True)


def test_startup_recovery_fails_interrupted_runs_without_replay(session_factory, demo):
    runtime = runtime_for(session_factory)
    owner = user_for(session_factory, demo["owner_id"])

    with session_factory() as db:
        conversation = Conversation(
            user_id=owner.id,
            shop_id=owner.shop_id,
            thread_id="conv-interrupted-1",
            title="Interrupted",
        )
        db.add(conversation)
        db.flush()
        db.add(
            Message(
                conversation_id=conversation.id,
                sender=SenderType.USER,
                content="Ali Raza ka 500 payment record karo",
            )
        )
        run = AgentRun(
            conversation_id=conversation.id,
            user_id=owner.id,
            status=AgentRunStatus.RUNNING,
        )
        db.add(run)
        db.commit()
        run_id = run.id
        conversation_id = conversation.id

    recovered = runtime.recover_interrupted_runs()
    runtime.executor.shutdown(wait=True)

    assert recovered == 1
    with session_factory() as db:
        run = db.get(AgentRun, run_id)
        assert run.status == AgentRunStatus.FAILED
        assert run.error == "agent_runtime_interrupted"
        assert run.completed_at is not None
        assistant = db.scalar(
            select(Message).where(
                Message.conversation_id == conversation_id,
                Message.sender == SenderType.ASSISTANT,
            )
        )
        assert assistant is not None
        assert "restarted" in assistant.content.lower()
        event = db.scalar(
            select(AgentEvent).where(
                AgentEvent.agent_run_id == run_id,
                AgentEvent.event_type == "RUN_INTERRUPTED",
            )
        )
        assert event is not None
        assert db.scalar(select(func.count(LedgerEntry.id)).where(LedgerEntry.source == LedgerSource.PAYMENT)) == 0

    # A second startup must not touch the already-failed run or add a message.
    runtime2 = runtime_for(session_factory)
    assert runtime2.recover_interrupted_runs() == 0
    runtime2.executor.shutdown(wait=True)
    with session_factory() as db:
        assert (
            db.scalar(
                select(func.count(Message.id)).where(Message.conversation_id == conversation_id)
            )
            == 2
        )
