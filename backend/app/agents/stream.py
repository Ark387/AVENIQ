"""Server-Sent Events for live agent activity.

The generator uses a short-lived SQLite session per poll and runs in
Starlette's threadpool, so it never blocks the event loop or holds a request
session. A client disconnect only stops the generator; the queued/executing
turn continues in the single-worker executor.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from typing import Callable, Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AgentEvent, AgentRun, AgentRunStatus
from app.services import ai_read

TERMINAL_STATUSES = {
    AgentRunStatus.COMPLETED.value,
    AgentRunStatus.WAITING_APPROVAL.value,
    AgentRunStatus.FAILED.value,
    AgentRunStatus.CANCELLED.value,
}


def _json(value) -> str:
    def default(item):
        if isinstance(item, datetime):
            return item.isoformat()
        return str(item)

    return json.dumps(value, default=default, separators=(",", ":"))


def _frame(event: str, data, event_id: int | None = None) -> str:
    lines = []
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event}")
    lines.append(f"data: {_json(data)}")
    return "\n".join(lines) + "\n\n"


def run_event_stream(
    session_factory: Callable[[], Session],
    *,
    run_id: int,
    after_id: int = 0,
    poll_seconds: float = 0.7,
    timeout_seconds: int = 900,
    heartbeat_seconds: float = 15.0,
) -> Iterator[str]:
    cursor = max(0, after_id)
    started = time.monotonic()
    last_write = started

    yield "retry: 2000\n\n"

    while True:
        with session_factory() as db:
            run = db.get(AgentRun, run_id)
            if run is None:
                yield _frame("stream.error", {"code": "run_not_found"})
                return
            rows = list(
                db.scalars(
                    select(AgentEvent)
                    .where(AgentEvent.agent_run_id == run_id, AgentEvent.id > cursor)
                    .order_by(AgentEvent.id.asc())
                    .limit(100)
                )
            )
            payloads = [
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
            ]
            status = run.status.value
            terminal_payload = (
                ai_read.terminal_turn_payload(db, run)
                if status in TERMINAL_STATUSES
                else None
            )

        for payload in payloads:
            cursor = payload["id"]
            yield _frame("agent.event", payload, event_id=payload["id"])
            last_write = time.monotonic()

        if payloads:
            # Drain the backlog immediately; sleep only when caught up.
            continue

        if terminal_payload is not None:
            yield _frame(
                "run.status", {"run_id": run_id, "status": status}
            )
            yield _frame("turn.completed", terminal_payload)
            return

        now = time.monotonic()
        if now - started >= timeout_seconds:
            yield _frame(
                "stream.timeout",
                {
                    "run_id": run_id,
                    "status": status,
                    "last_event_id": cursor,
                    "retry_after_ms": 1000,
                },
            )
            return
        if now - last_write >= heartbeat_seconds:
            yield ": heartbeat\n\n"
            last_write = now

        time.sleep(max(0.05, poll_seconds))
