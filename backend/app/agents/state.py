"""Typed shared state for the AVENIQ agent graph.

Everything stored here must be serialisable by the checkpointer: primitives,
lists, dicts and LangChain messages only. No ORM objects, Pydantic models or
Decimal values are placed in state.
"""

from __future__ import annotations

import enum
import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

GRAPH_VERSION = 1


class Intent(str, enum.Enum):
    ORDER = "ORDER"
    ORDER_COMPLETE = "ORDER_COMPLETE"
    ORDER_CANCEL = "ORDER_CANCEL"
    KHATA = "KHATA"
    PAYMENT = "PAYMENT"
    INVENTORY = "INVENTORY"
    REPORT = "REPORT"
    INSIGHT = "INSIGHT"
    UNKNOWN = "UNKNOWN"


class ExecutionStatus(str, enum.Enum):
    NONE = "NONE"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTED = "EXECUTED"
    REJECTED = "REJECTED"
    STALE = "STALE"
    FAILED = "FAILED"


class AgentState(TypedDict, total=False):
    # Identity: written by the runtime/prepare node, never from model output.
    user_id: int
    shop_id: int
    user_role: str
    conversation_id: int
    thread_id: str
    agent_run_id: int
    graph_version: int

    user_message: str
    messages: Annotated[list[AnyMessage], add_messages]
    # Earlier user/assistant lines of this conversation, newest last.
    history: list[dict[str, str]]

    # Routing
    detected_intent: str
    entities: dict[str, Any]
    selected_agents: list[str]
    clarification: str | None

    # Results
    specialist_results: Annotated[list[dict[str, Any]], operator.add]
    tool_events: Annotated[list[dict[str, Any]], operator.add]
    tool_call_count: int
    llm_provider: str | None

    # Human approval
    pending_action: dict[str, Any] | None
    approval_id: int | None
    gate_decision: str | None
    execution_status: str
    execution_result: dict[str, Any] | None

    final_response: str
    # Set when a node already produced a grounded, model-written answer.
    natural_answer: bool
    error: str | None
