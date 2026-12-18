"""Grounded free-form answers.

The owner can ask any read-only question ("how much did I sell today?",
"which product sells most?", "kitne customers hain?"). Instead of forcing such a
question into one of the write intents, this node:

1. reads one compact fact sheet through the secured, shop-scoped tool;
2. shows the fact sheet to the model and asks it to answer the question;
3. rejects any reply that contains a number the fact sheet does not contain;
4. falls back to the plain fact sheet when the model is unavailable.

Figures therefore always come from the database.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents import events
from app.agents.context import AgentDeps
from app.agents.formatters import overview_excerpt, overview_text
from app.agents.nodes.base import clarify, history_text, result, tool_ctx
from app.agents.prompts import INSIGHT_ANSWER_PROMPT
from app.agents.state import AgentState
from app.tools.registry import invoke

logger = logging.getLogger("aveniq.agents.insight")

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[str]:
    seen: set[str] = set()
    for raw in _NUMBER.findall(text or ""):
        cleaned = raw.replace(",", "")
        seen.add(cleaned)
        if "." in cleaned:
            seen.add(cleaned.rstrip("0").rstrip("."))
            seen.add(cleaned.split(".")[0])
    return seen


def _grounded(reply: str, facts_text: str) -> bool:
    """True when every number in the reply also appears in the fact sheet."""
    allowed = _numbers(facts_text)
    return _numbers(reply) <= allowed


def _answer(deps: AgentDeps, state: AgentState, facts_text: str) -> str | None:
    try:
        if deps.gateway.plan() == ["mock"]:
            return None
    except Exception:  # noqa: BLE001 - a stub gateway must not break the turn
        return None

    message = (state.get("user_message") or "").strip() or "(no message text)"
    history = history_text(state, limit=6)
    payload = f"Owner message:\n{message}\n"
    if history:
        payload += f"\nConversation so far:\n{history}\n"
    payload += f"\nFact sheet:\n{facts_text}"

    try:
        response = deps.gateway.generate(
            [SystemMessage(content=INSIGHT_ANSWER_PROMPT), HumanMessage(content=payload)],
            max_retries=0,
        )
    except Exception as exc:  # noqa: BLE001 - wording must never fail a turn
        logger.info("Grounded answer skipped: %s", type(exc).__name__)
        return None

    reply = (response.text or "").strip()
    if not reply or len(reply) > 1500:
        return None
    if not _grounded(reply, facts_text):
        logger.info("Grounded answer rejected: unverified number")
        return None

    events.record(
        deps.session_factory,
        agent_run_id=int(state["agent_run_id"]),
        agent_name="insight",
        event_type="LLM_ANSWER",
        summary=f"Answer written via {response.provider}",
    )
    return reply


def insight_agent(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        ctx = tool_ctx(deps, state)
        outcome = invoke(ctx, "get_shop_overview", {}, agent_name="insight")
        if not outcome.ok:
            return clarify(
                outcome.error_message or "The shop summary is unavailable right now.",
                agent="insight",
            )

        currency = str(outcome.data.get("currency") or deps.settings.default_currency)
        facts_text = overview_text(outcome.data, currency)
        answer = _answer(deps, state, facts_text)

        return {
            "selected_agents": ["insight"],
            "final_response": answer
            or overview_excerpt(outcome.data, state.get("user_message") or "", currency),
            "clarification": None,
            "execution_status": "NONE",
            "natural_answer": True,
            "specialist_results": [result("insight", outcome.data, outcome.summary)],
        }

    return node
