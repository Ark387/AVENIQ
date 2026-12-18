"""Application wiring for the Phase 3 agent layer.

The container is started once in the FastAPI lifespan and closed on shutdown.
Phase 4 routes will read ``app.state.agents.runtime``; no HTTP surface is added
in Phase 3.
"""

from __future__ import annotations

from typing import Callable

from sqlalchemy.orm import Session

from app.agents.checkpoints import AgentCheckpointer
from app.agents.context import AgentDeps
from app.agents.executor import AgentExecutor
from app.agents.graph import build_agent_graph
from app.agents.llm import build_agent_gateway
from app.agents.runtime import AgentRuntime


class AgentContainer:
    def __init__(self, *, session_factory: Callable[[], Session], settings) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.checkpointer: AgentCheckpointer | None = None
        self.executor: AgentExecutor | None = None
        self.deps: AgentDeps | None = None
        self.runtime: AgentRuntime | None = None

    def start(self) -> AgentRuntime:
        gateway = build_agent_gateway(self.settings)
        deps = AgentDeps(
            gateway=gateway,
            session_factory=self.session_factory,
            settings=self.settings,
        )
        checkpointer = AgentCheckpointer(self.settings.checkpoint_database_url)
        saver = checkpointer.open()
        graph = build_agent_graph(deps, saver)
        executor = AgentExecutor(max_pending=self.settings.agent_queue_capacity)
        self.checkpointer = checkpointer
        self.executor = executor
        self.deps = deps
        self.runtime = AgentRuntime(
            graph=graph,
            session_factory=self.session_factory,
            settings=self.settings,
            executor=executor,
        )
        # A crash may have left runs RUNNING. Fail them visibly; never replay a
        # graph invocation that may already have committed business records.
        self.runtime.recover_interrupted_runs()
        return self.runtime

    def close(self) -> None:
        if self.executor is not None:
            self.executor.shutdown(wait=True)
            self.executor = None
        if self.checkpointer is not None:
            self.checkpointer.close()
        self.runtime = None
        self.deps = None
        self.checkpointer = None
