"""Parallel read-only reporting.

The supervisor fans out with ``Send`` to three report nodes that share no
writes, and ``analytics_agent`` joins the three results into one response.
"""

from __future__ import annotations

from typing import Any

from app.agents.context import AgentDeps
from app.agents.formatters import report_text
from app.agents.nodes.base import clarify, result, tool_ctx
from app.agents.state import AgentState
from app.tools.registry import invoke


def _report_node(deps: AgentDeps, name: str, tool_name: str):
    def node(state: AgentState) -> dict[str, Any]:
        ctx = tool_ctx(deps, state)
        outcome = invoke(ctx, tool_name, {}, agent_name=name)
        entry = {
            "agent": name,
            "ok": outcome.ok,
            "data": outcome.data,
            "summary": outcome.summary,
        }
        if not outcome.ok:
            entry["error"] = outcome.error_message
        return {"specialist_results": [entry]}

    return node


def build_report_nodes(deps: AgentDeps) -> dict[str, Any]:
    return {
        "report_sales": _report_node(deps, "report_sales", "get_daily_report_facts"),
        "report_khata": _report_node(deps, "report_khata", "get_khata_summary"),
        "report_inventory": _report_node(deps, "report_inventory", "get_low_stock_products"),
    }


def analytics_node(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        ctx = tool_ctx(deps, state)
        by_agent = {
            str(entry.get("agent")): entry
            for entry in state.get("specialist_results", [])
            if entry.get("ok")
        }

        facts_entry = by_agent.get("report_sales")
        if facts_entry is None:
            outcome = invoke(ctx, "get_daily_report_facts", {}, agent_name="analytics")
            if not outcome.ok:
                return clarify(outcome.error_message or "The report facts are unavailable.", agent="analytics")
            facts = outcome.data
            sales_summary = outcome.summary
        else:
            facts = facts_entry["data"]
            sales_summary = facts_entry.get("summary")

        top = invoke(ctx, "get_top_products", {"limit": 3}, agent_name="analytics")
        extra: dict[str, Any] = {
            "top_products": top.data.get("products", []) if top.ok else [],
            "khata": by_agent.get("report_khata", {}).get("data", {}),
            "low_stock": by_agent.get("report_inventory", {}).get("data", {}).get("products", []),
        }
        currency = facts.get("currency", deps.settings.default_currency)
        text = report_text(facts, currency, extra)

        merged = {
            "facts": facts,
            "khata": extra["khata"],
            "low_stock_count": len(extra["low_stock"]),
            "top_products": extra["top_products"],
        }
        return {
            "selected_agents": ["sales", "khata", "inventory", "analytics"],
            "final_response": text,
            "execution_status": "NONE",
            "specialist_results": [result("analytics", merged, sales_summary)],
        }

    return node
