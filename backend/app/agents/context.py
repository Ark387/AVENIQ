"""Dependencies captured by graph nodes.

Nodes are closures over a frozen AgentDeps instance; nothing here is stored in
checkpointed state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.llm.gateway import LLMGateway


@dataclass(frozen=True)
class AgentDeps:
    gateway: LLMGateway
    session_factory: Callable[[], Session]
    settings: Settings
