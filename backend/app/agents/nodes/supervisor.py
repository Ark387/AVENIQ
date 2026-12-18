"""Supervisor: classify the turn and route work."""

from __future__ import annotations

from typing import Any

from langgraph.types import Send

from app.agents.context import AgentDeps
from app.agents.prompts import SUPERVISOR_PROMPT
from app.agents.schemas import SupervisorDecision
from app.agents.state import AgentState, Intent
from app.agents.nodes.base import decide, failure
from app.agents.formatters import clarification_text

_AGENT_FOR_INTENT = {
    Intent.ORDER: "order_agent",
    Intent.ORDER_COMPLETE: "order_agent",
    Intent.ORDER_CANCEL: "order_agent",
    Intent.KHATA: "khata_agent",
    Intent.PAYMENT: "khata_agent",
    Intent.INVENTORY: "inventory_agent",
    Intent.REPORT: "analytics_agent",
    Intent.INSIGHT: "insight_agent",
}


def supervisor_node(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        try:
            decision, provider = decide(
                deps,
                SupervisorDecision,
                SUPERVISOR_PROMPT,
                state,
                agent_name="supervisor",
                with_history=True,
            )
        except Exception as exc:  # noqa: BLE001 - surface a safe message, never internals
            return failure(
                "The AI planner is unavailable right now. No shop data was changed.",
                agent="supervisor",
            )
        assert isinstance(decision, SupervisorDecision)

        if decision.needs_clarification and decision.clarification:
            return {
                "detected_intent": "UNKNOWN",
                "selected_agents": [],
                "llm_provider": provider,
                "final_response": clarification_text(decision.clarification),
                "clarification": clarification_text(decision.clarification),
                "execution_status": "NONE",
            }

        intent = decision.intent if decision.intent in _AGENT_FOR_INTENT or decision.intent == "UNKNOWN" else "UNKNOWN"
        update: dict[str, Any] = {
            "detected_intent": intent,
            "selected_agents": list(decision.agents) or ([intent.lower()] if intent != "UNKNOWN" else []),
            "llm_provider": provider,
            "clarification": None,
            "execution_status": "NONE",
        }
        if intent == "UNKNOWN":
            # Not ambiguous, just outside the write intents: answer it from shop facts.
            update["detected_intent"] = Intent.INSIGHT.value
            update["selected_agents"] = ["insight"]
        return update

    return node


def route_supervisor(state: AgentState) -> Any:
    intent = state.get("detected_intent", "UNKNOWN")
    if state.get("clarification") or intent == "UNKNOWN":
        return "respond"
    if intent == Intent.REPORT.value:
        return [
            Send("report_sales", state),
            Send("report_khata", state),
            Send("report_inventory", state),
        ]
    return _AGENT_FOR_INTENT.get(Intent(intent), "respond")
