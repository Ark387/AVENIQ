"""Tool execution context.

Identity comes from the authenticated runtime, never from LLM output. Tools
open their own sessions and re-verify the user against this context.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from sqlalchemy.orm import Session

from app.agents.guardrails import ToolBudget


@dataclass
class ToolContext:
    user_id: int
    shop_id: int
    conversation_id: int
    agent_run_id: int
    session_factory: Callable[[], Session]
    budget: ToolBudget = field(default_factory=ToolBudget)
