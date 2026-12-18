"""Compile the AVENIQ agent graph.

Shape:
  prepare -> supervisor -> {order, khata, inventory} -> [approval_gate] -> respond -> finalize
  prepare -> supervisor -> Send(report_sales, report_khata, report_inventory) -> analytics -> respond
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, StateGraph

from app.agents.context import AgentDeps
from app.agents.nodes.approval import approval_gate, execute_action, route_after_gate
from app.agents.nodes.reports import analytics_node, build_report_nodes
from app.agents.nodes.insight import insight_agent
from app.agents.nodes.respond import respond_node
from app.agents.nodes.specialists import inventory_agent, khata_agent, order_agent
from app.agents.nodes.supervisor import route_supervisor, supervisor_node
from app.agents.state import GRAPH_VERSION, AgentState


def _prepare(state: AgentState) -> dict[str, Any]:
    return {"graph_version": GRAPH_VERSION, "execution_status": "NONE"}


def _finalize(state: AgentState) -> dict[str, Any]:
    return {}


def _after_specialist(state: AgentState) -> str:
    if state.get("execution_status") == "AWAITING_APPROVAL" and state.get("approval_id"):
        return "approval_gate"
    return "respond"


def build_agent_graph(deps: AgentDeps, checkpointer=None):
    graph = StateGraph(AgentState)

    graph.add_node("prepare", _prepare)
    graph.add_node("supervisor", supervisor_node(deps))
    graph.add_node("order_agent", order_agent(deps))
    graph.add_node("khata_agent", khata_agent(deps))
    graph.add_node("inventory_agent", inventory_agent(deps))
    graph.add_node("insight_agent", insight_agent(deps))
    for name, node in build_report_nodes(deps).items():
        graph.add_node(name, node)
    graph.add_node("analytics_agent", analytics_node(deps))
    graph.add_node("approval_gate", approval_gate(deps))
    graph.add_node("execute_action", execute_action(deps))
    graph.add_node("respond", respond_node(deps))
    graph.add_node("finalize", _finalize)

    graph.set_entry_point("prepare")
    graph.add_edge("prepare", "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        route_supervisor,
        {
            "order_agent": "order_agent",
            "khata_agent": "khata_agent",
            "inventory_agent": "inventory_agent",
            "insight_agent": "insight_agent",
            "respond": "respond",
        },
    )

    graph.add_conditional_edges("order_agent", _after_specialist, {"approval_gate": "approval_gate", "respond": "respond"})
    graph.add_conditional_edges("khata_agent", _after_specialist, {"approval_gate": "approval_gate", "respond": "respond"})
    graph.add_edge("inventory_agent", "respond")
    graph.add_edge("insight_agent", "respond")

    for name in ("report_sales", "report_khata", "report_inventory"):
        graph.add_edge(name, "analytics_agent")
    graph.add_edge("analytics_agent", "respond")

    graph.add_conditional_edges(
        "approval_gate", route_after_gate, {"execute_action": "execute_action", "respond": "respond"}
    )
    graph.add_edge("execute_action", "respond")
    graph.add_edge("respond", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile(checkpointer=checkpointer)
