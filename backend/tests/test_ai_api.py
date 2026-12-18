"""AI interaction API read tests (Phase 4A).

Covers authentication, strict per-user conversation ownership, shop isolation,
history pagination, run status mapping and the event timeline.
"""

from __future__ import annotations

import json
import uuid

import pytest

from app.models import (
    AgentEvent,
    AgentRun,
    AgentRunStatus,
    Approval,
    ApprovalStatus,
    Conversation,
    Message,
    SenderType,
)


def seed_conversation(
    session_factory,
    *,
    user_id: int,
    shop_id: int,
    title: str = "Test conversation",
    contents: tuple[str, ...] = ("Hello", "Hi, how can I help?"),
    run_status: AgentRunStatus = AgentRunStatus.COMPLETED,
    error: str | None = None,
    created_by: str = "order",
) -> dict:
    with session_factory() as db:
        conversation = Conversation(
            user_id=user_id,
            shop_id=shop_id,
            thread_id=f"conv-test-{uuid.uuid4().hex}",
            title=title,
        )
        db.add(conversation)
        db.flush()

        messages = []
        for index, content in enumerate(contents):
            message = Message(
                conversation_id=conversation.id,
                sender=SenderType.USER if index % 2 == 0 else SenderType.ASSISTANT,
                content=content,
                metadata_json=json.dumps({"run_id": None, "unexpected": "secret"}),
            )
            db.add(message)
            messages.append(message)

        run = AgentRun(
            conversation_id=conversation.id,
            user_id=user_id,
            status=run_status,
            detected_intent="ORDER",
            selected_agent=created_by,
            provider="mock",
            final_response="Final assistant response",
            error=error,
        )
        db.add(run)
        db.flush()

        event = AgentEvent(
            agent_run_id=run.id,
            agent_name=created_by,
            event_type="TOOL_CALL",
            tool_name="search_customers",
            status="OK",
            summary="lookup",
        )
        db.add(event)
        db.commit()

        return {
            "conversation_id": conversation.id,
            "run_id": run.id,
            "message_ids": [message.id for message in messages],
            "event_id": event.id,
        }


def seed_pending_approval(session_factory, *, user_id: int, shop_id: int, run_id: int) -> int:
    with session_factory() as db:
        approval = Approval(
            shop_id=shop_id,
            user_id=user_id,
            agent_run_id=run_id,
            action_type="KHATA_PAYMENT",
            payload_json=json.dumps(
                {"summary": "Record a payment", "display": {"amount": "500.00"}}
            ),
            status=ApprovalStatus.PENDING,
        )
        db.add(approval)
        db.commit()
        return approval.id


AUTH_PATHS = [
    "/api/v1/ai/conversations",
    "/api/v1/ai/conversations/1",
    "/api/v1/ai/conversations/1/messages",
    "/api/v1/ai/runs/1",
    "/api/v1/ai/runs/1/events",
]


@pytest.mark.parametrize("path", AUTH_PATHS)
def test_ai_read_endpoints_require_authentication(client, path):
    response = client.get(path)
    assert response.status_code == 401
    assert response.json()["code"] in {"missing_token", "not_authenticated"}


def test_conversation_list_is_scoped_to_the_user(client, demo, session_factory):
    mine = seed_conversation(
        session_factory, user_id=demo["owner_id"], shop_id=demo["shop_id"], title="Mine"
    )
    seed_conversation(
        session_factory, user_id=demo["staff_id"], shop_id=demo["shop_id"], title="Staff chat"
    )

    response = client.get("/api/v1/ai/conversations", headers=demo["owner_headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["conversation_id"] for item in body["items"]] == [mine["conversation_id"]]
    assert body["items"][0]["title"] == "Mine"
    assert body["items"][0]["message_count"] == 2


def test_owner_cannot_read_staff_conversation(client, demo, session_factory):
    staff_conversation = seed_conversation(
        session_factory, user_id=demo["staff_id"], shop_id=demo["shop_id"]
    )

    response = client.get(
        f"/api/v1/ai/conversations/{staff_conversation['conversation_id']}",
        headers=demo["owner_headers"],
    )

    assert response.status_code == 404
    assert response.json()["code"] == "conversation_not_found"


def test_other_shop_cannot_read_conversation_or_run(client, demo, other_shop, session_factory):
    seeded = seed_conversation(
        session_factory, user_id=demo["owner_id"], shop_id=demo["shop_id"]
    )

    for path in (
        f"/api/v1/ai/conversations/{seeded['conversation_id']}",
        f"/api/v1/ai/conversations/{seeded['conversation_id']}/messages",
        f"/api/v1/ai/runs/{seeded['run_id']}",
        f"/api/v1/ai/runs/{seeded['run_id']}/events",
    ):
        response = client.get(path, headers=other_shop["owner_headers"])
        assert response.status_code == 404, path


def test_conversation_detail_includes_latest_run_and_pending_approval(
    client, demo, session_factory
):
    seeded = seed_conversation(
        session_factory,
        user_id=demo["owner_id"],
        shop_id=demo["shop_id"],
        run_status=AgentRunStatus.WAITING_APPROVAL,
    )
    approval_id = seed_pending_approval(
        session_factory,
        user_id=demo["owner_id"],
        shop_id=demo["shop_id"],
        run_id=seeded["run_id"],
    )

    response = client.get(
        f"/api/v1/ai/conversations/{seeded['conversation_id']}",
        headers=demo["owner_headers"],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["latest_run"]["run_id"] == seeded["run_id"]
    assert body["latest_run"]["status"] == "WAITING_APPROVAL"
    assert body["latest_run"]["approval_id"] == approval_id
    assert body["pending_approval"]["approval_id"] == approval_id
    assert body["pending_approval"]["requested_by"]["user_id"] == demo["owner_id"]


def test_message_history_paginates_oldest_last(client, demo, session_factory):
    seeded = seed_conversation(
        session_factory,
        user_id=demo["owner_id"],
        shop_id=demo["shop_id"],
        contents=("m1", "m2", "m3", "m4", "m5"),
    )
    conversation_id = seeded["conversation_id"]

    first = client.get(
        f"/api/v1/ai/conversations/{conversation_id}/messages?limit=2",
        headers=demo["owner_headers"],
    )
    assert first.status_code == 200
    body = first.json()
    assert [item["content"] for item in body["items"]] == ["m4", "m5"]
    assert body["has_more"] is True
    assert body["items"][0]["metadata"] == {"run_id": None}

    before_id = seeded["message_ids"][3]
    second = client.get(
        f"/api/v1/ai/conversations/{conversation_id}/messages?limit=10&before_id={before_id}",
        headers=demo["owner_headers"],
    )
    body = second.json()
    assert [item["content"] for item in body["items"]] == ["m1", "m2", "m3"]
    assert body["has_more"] is False


def test_unknown_error_is_mapped_to_a_safe_code(client, demo, session_factory):
    seeded = seed_conversation(
        session_factory,
        user_id=demo["owner_id"],
        shop_id=demo["shop_id"],
        run_status=AgentRunStatus.FAILED,
        error="Traceback: secret provider key sk-live-123",
    )

    response = client.get(f"/api/v1/ai/runs/{seeded['run_id']}", headers=demo["owner_headers"])

    assert response.status_code == 200
    body = response.json()
    assert body["error_code"] == "agent_runtime_error"
    assert "sk-live" not in response.text
    assert "Traceback" not in response.text
    assert body["agents"] == ["order"]


def test_event_timeline_resumes_after_cursor(client, demo, session_factory):
    seeded = seed_conversation(
        session_factory, user_id=demo["owner_id"], shop_id=demo["shop_id"]
    )
    conversation_id = seeded["conversation_id"]
    run_id = seeded["run_id"]

    with session_factory() as db:
        db.add_all(
            [
                AgentEvent(
                    agent_run_id=run_id,
                    agent_name="order",
                    event_type="TOOL_RESULT",
                    status="OK",
                    summary="second",
                ),
                AgentEvent(
                    agent_run_id=run_id,
                    agent_name="order",
                    event_type="FINALIZE",
                    status="OK",
                    summary="third",
                ),
            ]
        )
        db.commit()

    response = client.get(
        f"/api/v1/ai/runs/{run_id}/events?after_id={seeded['event_id']}&limit=10",
        headers=demo["owner_headers"],
    )

    assert response.status_code == 200
    body = response.json()
    assert [item["summary"] for item in body["items"]] == ["second", "third"]
    assert body["next_after_id"] == body["items"][-1]["id"]
    assert body["has_more"] is False
    assert body["run_status"] == "COMPLETED"
