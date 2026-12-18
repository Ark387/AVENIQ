"""Agent activity persistence.

Events are written immediately in their own short transaction so the UI can
show a live timeline even while the graph is paused at an approval interrupt.
Payloads never contain prompts, API keys or chain-of-thought.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models import AgentEvent, AgentRun, AgentRunStatus

logger = logging.getLogger("aveniq.agents")


def record(
    session_factory: Callable[[], Session],
    *,
    agent_run_id: int,
    agent_name: str,
    event_type: str,
    tool_name: str | None = None,
    status: str = "OK",
    summary: str | None = None,
) -> None:
    try:
        with session_factory() as db:
            db.add(
                AgentEvent(
                    agent_run_id=agent_run_id,
                    agent_name=agent_name,
                    event_type=event_type,
                    tool_name=tool_name,
                    status=status,
                    summary=summary,
                )
            )
            db.commit()
    except Exception:  # pragma: no cover - observability must not break a run
        logger.warning("Could not persist agent event %s", event_type)


def update_run(
    session_factory: Callable[[], Session],
    run_id: int,
    *,
    status: AgentRunStatus | None = None,
    detected_intent: str | None = None,
    selected_agent: str | None = None,
    provider: str | None = None,
    final_response: str | None = None,
    error: str | None = None,
    completed: bool = False,
    fields: dict[str, Any] | None = None,
) -> None:
    with session_factory() as db:
        run = db.get(AgentRun, run_id)
        if run is None:
            return
        if status is not None:
            run.status = status
        if detected_intent is not None:
            run.detected_intent = detected_intent
        if selected_agent is not None:
            run.selected_agent = selected_agent
        if provider is not None:
            run.provider = provider
        if final_response is not None:
            run.final_response = final_response
        if error is not None:
            run.error = error
        if completed:
            run.completed_at = utcnow()
        for key, value in (fields or {}).items():
            setattr(run, key, value)
        db.commit()
