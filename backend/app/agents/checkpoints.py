"""LangGraph checkpoint storage.

A dedicated SQLite file keeps workflow state separate from business records.
One connection is shared by the compiled graph; SQLite serialises writes and
the local MVP has deliberately low concurrency.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from app.db.session import sqlite_path_from_url


class AgentCheckpointer:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self._connection: sqlite3.Connection | None = None
        self._saver: SqliteSaver | None = None

    @property
    def saver(self) -> SqliteSaver:
        if self._saver is None:
            raise RuntimeError("Checkpointer has not been opened")
        return self._saver

    def open(self) -> SqliteSaver:
        path = sqlite_path_from_url(self.database_url)
        if path is None:
            raise ValueError("Checkpoints require a SQLite database URL")
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(path), check_same_thread=False)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=5000")
        self._connection = connection
        self._saver = SqliteSaver(connection)
        self._saver.setup()
        return self._saver

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
            self._saver = None
