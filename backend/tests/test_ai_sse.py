"""SSE streaming tests (Phase 4D): replay, reconnect, auth and disconnects."""

from __future__ import annotations

import json
import time
from decimal import Decimal

import pytest

from app.agents.stream import run_event_stream
from app.models import AgentRun, AgentRunStatus, Conversation, User
from app.services import khata as khata_service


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


def read_stream(client, url: str, headers: dict, *, max_events: int | None = None) -> list[dict]:
    events: list[dict] = []
    with client.stream("GET", url, headers=headers) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        current: dict = {}
        for line in response.iter_lines():
            if line == "":
                if current:
                    events.append(current)
                    current = {}
                    if max_events is not None and len(events) >= max_events:
                        break
                continue
            if line.startswith("event: "):
                current["event"] = line[len("event: ") :]
            elif line.startswith("id: "):
                current["id"] = int(line[len("id: ") :])
            elif line.startswith("data: "):
                current["data"] = json.loads(line[len("data: ") :])
    return events


def start_run(client, headers, message: str = "Hello there") -> dict:
    response = client.post("/api/v1/ai/chat", json={"message": message}, headers=headers)
    assert response.status_code == 202, response.text
    return response.json()


def wait_terminal(client, headers, run_id: int, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/v1/ai/runs/{run_id}", headers=headers).json()
        if body["status"] != "RUNNING":
            return body
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_stream_requires_authentication(ai_client):
    assert ai_client.get("/api/v1/ai/runs/1/events/stream").status_code == 401


def test_other_shop_cannot_stream(ai_client, demo, other_shop, session_factory):
    with session_factory() as db:
        conversation = Conversation(
            user_id=demo["owner_id"],
            shop_id=demo["shop_id"],
            thread_id="conv-sse-foreign-1",
            title="Private",
        )
        db.add(conversation)
        db.flush()
        run = AgentRun(
            conversation_id=conversation.id,
            user_id=demo["owner_id"],
            status=AgentRunStatus.COMPLETED,
        )
        db.add(run)
        db.commit()
        run_id = run.id

    response = ai_client.get(
        f"/api/v1/ai/runs/{run_id}/events/stream", headers=other_shop["owner_headers"]
    )
    assert response.status_code == 404


def test_stream_replays_events_and_closes_on_terminal(ai_client, demo):
    accepted = start_run(ai_client, demo["owner_headers"])
    run = wait_terminal(ai_client, demo["owner_headers"], accepted["run_id"])

    raw_lines: list[str] = []
    events: list[dict] = []
    with ai_client.stream(
        "GET", f"/api/v1/ai/runs/{accepted['run_id']}/events/stream", headers=demo["owner_headers"]
    ) as response:
        assert response.status_code == 200
        current: dict = {}
        for line in response.iter_lines():
            raw_lines.append(line)
            if line == "":
                if current:
                    events.append(current)
                    current = {}
                continue
            if line.startswith("event: "):
                current["event"] = line[len("event: ") :]
            elif line.startswith("id: "):
                current["id"] = int(line[len("id: ") :])
            elif line.startswith("data: "):
                current["data"] = json.loads(line[len("data: ") :])

    kinds = [event["event"] for event in events]
    assert "agent.event" in kinds
    assert kinds[-2:] == ["run.status", "turn.completed"]

    agent_events = [event for event in events if event["event"] == "agent.event"]
    assert agent_events[0]["data"]["event_type"] == "TURN_STARTED"
    assert [event["id"] for event in agent_events] == sorted(
        event["id"] for event in agent_events
    )

    terminal = events[-1]["data"]
    assert terminal["run_id"] == accepted["run_id"]
    assert terminal["status"] == "COMPLETED"
    assert terminal["response"] == run["final_response"]

    raw = "\n".join(raw_lines)
    assert "api_key" not in raw.lower()
    assert "system prompt" not in raw.lower()


def test_reconnect_with_last_event_id_does_not_duplicate(ai_client, demo):
    accepted = start_run(ai_client, demo["owner_headers"])
    wait_terminal(ai_client, demo["owner_headers"], accepted["run_id"])
    url = f"/api/v1/ai/runs/{accepted['run_id']}/events/stream"

    first = read_stream(ai_client, url, demo["owner_headers"])
    agent_events = [event for event in first if event["event"] == "agent.event"]
    assert agent_events

    reconnect_headers = {
        **demo["owner_headers"],
        "Last-Event-ID": str(agent_events[-1]["id"]),
    }
    second = read_stream(ai_client, url, reconnect_headers)

    assert [event for event in second if event["event"] == "agent.event"] == []
    assert second[-1]["event"] == "turn.completed"
    assert second[-1]["data"]["run_id"] == accepted["run_id"]


def test_after_id_query_cursor_is_supported(ai_client, demo):
    accepted = start_run(ai_client, demo["owner_headers"])
    wait_terminal(ai_client, demo["owner_headers"], accepted["run_id"])
    first = read_stream(
        ai_client,
        f"/api/v1/ai/runs/{accepted['run_id']}/events/stream",
        demo["owner_headers"],
    )
    last_id = [event for event in first if event["event"] == "agent.event"][-1]["id"]

    second = read_stream(
        ai_client,
        f"/api/v1/ai/runs/{accepted['run_id']}/events/stream?after_id={last_id}",
        demo["owner_headers"],
    )
    assert [event for event in second if event["event"] == "agent.event"] == []
    assert second[-1]["event"] == "turn.completed"


def test_client_disconnect_does_not_cancel_the_run(ai_client, demo):
    accepted = start_run(ai_client, demo["owner_headers"])
    url = f"/api/v1/ai/runs/{accepted['run_id']}/events/stream"

    events = read_stream(ai_client, url, demo["owner_headers"], max_events=1)
    assert events

    run = wait_terminal(ai_client, demo["owner_headers"], accepted["run_id"])
    assert run["status"] == "COMPLETED"


def test_stream_terminal_payload_carries_pending_approval(ai_client, demo, credit):
    accepted = start_run(
        ai_client, demo["owner_headers"], "Ali Raza ka 500 payment record karo"
    )
    wait_terminal(ai_client, demo["owner_headers"], accepted["run_id"])

    events = read_stream(
        ai_client,
        f"/api/v1/ai/runs/{accepted['run_id']}/events/stream",
        demo["owner_headers"],
    )
    terminal = events[-1]["data"]
    assert terminal["status"] == "WAITING_APPROVAL"
    assert terminal["approval_id"] is not None
    assert terminal["completed_at"] is None


def test_timeout_event_ends_a_still_running_stream(session_factory, demo):
    with session_factory() as db:
        conversation = Conversation(
            user_id=demo["owner_id"],
            shop_id=demo["shop_id"],
            thread_id="conv-sse-timeout-1",
            title="Stuck",
        )
        db.add(conversation)
        db.flush()
        run = AgentRun(
            conversation_id=conversation.id,
            user_id=demo["owner_id"],
            status=AgentRunStatus.RUNNING,
        )
        db.add(run)
        db.commit()
        run_id = run.id

    frames = list(
        run_event_stream(
            session_factory,
            run_id=run_id,
            poll_seconds=0.02,
            timeout_seconds=0.15,
            heartbeat_seconds=0.0,
        )
    )
    events = [frame for frame in frames if frame.startswith("event: ")]
    assert any("event: stream.timeout" in frame for frame in events)
    assert any(frame.startswith(": heartbeat") for frame in frames)
    assert not any("turn.completed" in frame for frame in events)


def test_stream_contains_no_user_text_in_events(ai_client, demo):
    accepted = start_run(ai_client, demo["owner_headers"], "Hello there")
    wait_terminal(ai_client, demo["owner_headers"], accepted["run_id"])
    events = read_stream(
        ai_client,
        f"/api/v1/ai/runs/{accepted['run_id']}/events/stream",
        demo["owner_headers"],
    )
    summaries = " ".join(
        (event.get("data", {}).get("summary") or "")
        for event in events
        if event["event"] == "agent.event"
    ).lower()
    assert "hello there" not in summaries
    assert "system" not in summaries
