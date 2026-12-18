"""Shared node helpers.

Identity is copied from the runtime-written state; no helper accepts a shop id
or role from model output.
"""

from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from app.agents import events
from app.agents.context import AgentDeps
from app.agents.guardrails import MAX_TOOL_CALLS_PER_RUN, ToolBudget
from app.agents.state import AgentState
from app.tools.context import ToolContext


def tool_ctx(deps: AgentDeps, state: AgentState) -> ToolContext:
    return ToolContext(
        user_id=int(state["user_id"]),
        shop_id=int(state["shop_id"]),
        conversation_id=int(state["conversation_id"]),
        agent_run_id=int(state["agent_run_id"]),
        session_factory=deps.session_factory,
        budget=ToolBudget(MAX_TOOL_CALLS_PER_RUN),
    )


def history_text(state: AgentState, limit: int = 6) -> str:
    """Earlier turns of this conversation as short plain lines."""
    rows = state.get("history") or []
    lines: list[str] = []
    for row in rows[-limit:]:
        content = str(row.get("content") or "").strip().replace("\n", " ")[:300]
        if not content:
            continue
        speaker = "Owner" if row.get("role") == "user" else "Assistant"
        lines.append(f"{speaker}: {content}")
    return "\n".join(lines)


def decide(
    deps: AgentDeps,
    schema: type[BaseModel],
    prompt: str,
    state: AgentState,
    *,
    agent_name: str,
    with_history: bool = False,
) -> tuple[BaseModel, str]:
    """Ask the gateway for one typed decision and record it without content."""
    content = state["user_message"]
    if with_history:
        earlier = history_text(state)
        if earlier:
            content = f"Conversation so far:\n{earlier}\n\nCurrent message:\n{content}"
    response = deps.gateway.generate(
        [SystemMessage(content=prompt), HumanMessage(content=content)],
        schema=schema,
    )
    if response.data is None:  # pragma: no cover - gateway guarantees structured data
        raise RuntimeError("The planner returned no structured response")
    events.record(
        deps.session_factory,
        agent_run_id=int(state["agent_run_id"]),
        agent_name=agent_name,
        event_type="LLM_DECISION",
        summary=f"{schema.__name__} via {response.provider}",
    )
    return response.data, response.provider


def clarify(message: str, *, agent: str, provider: str | None = None, intent: str | None = None) -> dict[str, Any]:
    update: dict[str, Any] = {
        "final_response": message.strip(),
        "clarification": message.strip(),
        "selected_agents": [agent],
        "llm_provider": provider,
        "execution_status": "NONE",
    }
    # Keep the routed intent that was already saved for this turn.
    if intent is not None:
        update["detected_intent"] = intent
    return update


def failure(message: str, *, agent: str, provider: str | None = None) -> dict[str, Any]:
    return {
        "final_response": message.strip(),
        "selected_agents": [agent],
        "llm_provider": provider,
        # Reset routing so a saved intent from an earlier turn is never reused
        # after the planner fails.
        "detected_intent": "UNKNOWN",
        "clarification": None,
        "execution_status": "FAILED",
        "error": message.strip()[:400],
    }


def result(agent: str, data: dict[str, Any], summary: str | None = None) -> dict[str, Any]:
    entry: dict[str, Any] = {"agent": agent, "ok": True, "data": data}
    if summary:
        entry["summary"] = summary
    return entry
