from __future__ import annotations

from sqlalchemy import create_engine

from app.db.init_db import SCHEMA_VERSION, init_schema, schema_version

_V1_AGENT_RUNS = """
CREATE TABLE agent_runs (
    id INTEGER NOT NULL PRIMARY KEY,
    conversation_id INTEGER NOT NULL,
    user_id INTEGER,
    detected_intent VARCHAR(48),
    selected_agent VARCHAR(48),
    provider VARCHAR(24),
    status VARCHAR(24) NOT NULL,
    final_response TEXT,
    error TEXT,
    started_at DATETIME NOT NULL,
    completed_at DATETIME
)
"""


def test_v1_database_is_migrated_to_v2(tmp_path):
    url = f"sqlite:///{(tmp_path / 'v1.db').as_posix()}"
    engine = create_engine(url, future=True)

    # A Phase 1/2 database predates the idempotency column and schema stamp.
    with engine.begin() as connection:
        connection.exec_driver_sql(_V1_AGENT_RUNS)
        connection.exec_driver_sql(
            "CREATE TABLE schema_version (version INTEGER NOT NULL PRIMARY KEY, "
            "applied_at DATETIME NOT NULL)"
        )

    assert schema_version(engine) == 0

    init_schema(engine)

    with engine.connect() as connection:
        columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(agent_runs)").fetchall()
        }
        indexes = {
            row[1] for row in connection.exec_driver_sql("PRAGMA index_list(agent_runs)").fetchall()
        }
    assert "idempotency_key" in columns
    assert "uq_agent_runs_conversation_idempotency" in indexes
    assert schema_version(engine) == SCHEMA_VERSION == 2

    # Idempotent on a second application.
    init_schema(engine)
    assert schema_version(engine) == 2
    engine.dispose()
