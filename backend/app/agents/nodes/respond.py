"""Final response wording.

Two jobs:

1. Guarantee that every turn ends with a user-facing sentence.
2. When a hosted provider is active, let the model write the visible text.

The draft the model receives was built from verified tool results, so the model
rewords facts it did not choose. It never sees raw records and cannot change a
number, a balance or an ID.

Safety rules:
  * approval, rejection, stale and execution messages keep their exact text;
  * a reply that drops every figure from the draft is discarded;
  * a reply that is too long is discarded;
  * any provider failure silently falls back to the draft;
  * mock mode keeps the deterministic templates.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents import events
from app.agents.context import AgentDeps
from app.agents.nodes.base import history_text
from app.agents.state import AgentState

logger = logging.getLogger("aveniq.agents.respond")

_FALLBACK = "I could not complete that request. No shop records were changed."

COMPOSE_PROMPT = """You are AVENIQ, the assistant inside a small retail shop's operations app.
The owner sends a message. The backend sends a draft reply built from the shop's database.

Rewrite the draft as the reply the owner sees:
- Keep every number, product name, SKU, order reference and rupee amount exactly as in the draft.
- Do not add any new number, name, date, price, forecast or advice.
- Keep the important figures and the list items. Never answer with fewer facts than the draft.
- Lead with the direct answer, then the detail. Keep it under 120 words.
- If the draft is a question to the owner (a clarification), keep the same question and do not answer it yourself.
- If the owner greets you or asks what you can do, greet back in one line and say you can help with orders,
  customer credit (Khata), inventory and daily reports.
- Write in the same language as the owner's message:
  * owner wrote English -> reply in simple English;
  * owner wrote Roman Urdu (Urdu in Latin letters, for example "kitne products low stock hain")
    -> reply in simple Roman Urdu in Latin letters, the same style the owner used;
  * owner wrote Urdu script -> reply in Urdu script.
- Plain text only. No headings, no markdown tables, no emoji.

Return only the reply text."""


def _has_digits(text: str) -> bool:
    return bool(re.search(r"\d", text))


def _compose(deps: AgentDeps, state: AgentState, draft: str) -> str | None:
    """Ask the configured provider to write the visible reply, or return None."""
    if not getattr(deps.settings, "agent_natural_responses", False):
        return None

    try:
        plan = deps.gateway.plan()
    except Exception:  # noqa: BLE001 - a stub gateway must not break the turn
        return None

    # In mock mode the template text is better than a mock rewrite.
    if plan == ["mock"]:
        return None

    owner_message = (state.get("user_message") or "").strip() or "(no message text)"
    earlier = history_text(state, limit=4)
    payload = f"Owner message:\n{owner_message}\n"
    if earlier:
        payload += f"\nRecent conversation:\n{earlier}\n"
    payload += f"\nDraft reply:\n{draft}"

    try:
        response = deps.gateway.generate(
            [
                SystemMessage(content=COMPOSE_PROMPT),
                HumanMessage(content=payload),
            ],
            max_retries=0,
        )
    except Exception as exc:  # noqa: BLE001 - wording must never fail a turn
        logger.info("Answer rewrite skipped: %s", type(exc).__name__)
        return None

    reply = (response.text or "").strip()
    if not reply or len(reply) > 1500:
        return None
    if _has_digits(draft) and not _has_digits(reply):
        return None

    events.record(
        deps.session_factory,
        agent_run_id=int(state["agent_run_id"]),
        agent_name="respond",
        event_type="LLM_COMPOSE",
        summary=f"Reply written via {response.provider}",
    )
    return reply


def respond_node(deps: AgentDeps):
    def node(state: AgentState) -> dict[str, Any]:
        text = (state.get("final_response") or "").strip()

        if not text:
            if state.get("execution_status") == "AWAITING_APPROVAL":
                text = "This action is waiting for owner approval. Nothing has been changed yet."
            else:
                text = _FALLBACK
            return {"final_response": text}

        # Anything that reports a decision, a refusal or an execution keeps its
        # reviewed wording. Those sentences must not be paraphrased.
        if state.get("execution_status") != "NONE":
            return {}

        # The insight node already wrote a grounded, model-checked answer.
        if state.get("natural_answer"):
            return {}

        reply = _compose(deps, state, text)
        if reply is None:
            return {}
        return {"final_response": reply}

    return node
