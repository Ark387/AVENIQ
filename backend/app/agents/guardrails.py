"""Hard execution limits.

The graph is acyclic and additionally bounded by ``recursion_limit`` at
invocation time. These constants keep a single turn small even if a future
change introduces loops.
"""

from __future__ import annotations

MAX_TOOL_CALLS_PER_RUN = 10
MAX_INPUT_CHARS = 2000
MAX_LLM_REPAIRS = 1
RECURSION_LIMIT = 20


class ToolBudgetExceeded(RuntimeError):
    pass


class ToolBudget:
    """Per-run tool call counter. Not checkpointed: a budget is per invocation."""

    def __init__(self, limit: int = MAX_TOOL_CALLS_PER_RUN) -> None:
        self.limit = limit
        self.used = 0

    def consume(self) -> None:
        if self.used >= self.limit:
            raise ToolBudgetExceeded(f"Tool call limit of {self.limit} reached")
        self.used += 1
