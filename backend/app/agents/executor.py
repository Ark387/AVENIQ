"""Single-worker execution for agent turns.

The compiled LangGraph uses one shared SQLite checkpointer connection, so graph
invocations must not overlap. Every invocation - new chat, approval resume and
``?wait=true`` - is submitted here and queued behind at most ``max_pending``
running/queued tasks.

This is a local MVP mechanism, not a durable distributed job queue: a process
crash loses queued work. Startup recovery marks interrupted runs FAILED and
never replays them automatically.
"""

from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Callable

from app.core.errors import RateLimitError


class AgentExecutor:
    def __init__(self, *, max_pending: int = 8) -> None:
        self.max_pending = max(1, max_pending)
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="aveniq-turn")
        self._lock = threading.Lock()
        self._pending = 0
        self._closed = False

    @property
    def pending(self) -> int:
        with self._lock:
            return self._pending

    def acquire(self) -> None:
        """Reserve one running/queued slot, or reject with 429."""
        with self._lock:
            if self._closed:
                raise RateLimitError(
                    "The assistant is shutting down", code="executor_closed"
                )
            if self._pending >= self.max_pending:
                raise RateLimitError(
                    "The assistant is busy. Please retry shortly.", code="run_queue_full"
                )
            self._pending += 1

    def release(self) -> None:
        with self._lock:
            if self._pending > 0:
                self._pending -= 1

    def submit_reserved(self, fn: Callable[[], Any]) -> Future:
        """Submit work for an already reserved slot; the slot is released on completion."""
        try:
            return self._pool.submit(self._wrapped, fn)
        except BaseException:
            self.release()
            raise

    def run_reserved(self, fn: Callable[[], Any]) -> Any:
        return self.submit_reserved(fn).result()

    def run(self, fn: Callable[[], Any]) -> Any:
        self.acquire()
        return self.run_reserved(fn)

    def _wrapped(self, fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        finally:
            self.release()

    def shutdown(self, *, wait: bool = True) -> None:
        with self._lock:
            self._closed = True
        self._pool.shutdown(wait=wait, cancel_futures=False)
