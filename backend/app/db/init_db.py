"""Schema creation and versioned migrations.

The MVP uses ``create_all`` plus small idempotent migrations. Version 2 adds
``agent_runs.idempotency_key`` so a repeated chat submission cannot create a
second run (and therefore a second approval or payment).
"""

from __future__ import annotations

from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

SCHEMA_VERSION = 2

_V2_INDEX = "uq_agent_runs_conversation_idempotency"


def _migrate_v2(bind: Engine) -> None:
    with bind.begin() as connection:
        columns = {
            row[1]
            for row in connection.exec_driver_sql("PRAGMA table_info(agent_runs)").fetchall()
        }
        if "idempotency_key" not in columns:
            connection.exec_driver_sql(
                "ALTER TABLE agent_runs ADD COLUMN idempotency_key VARCHAR(80)"
            )
        connection.exec_driver_sql(
            f"CREATE UNIQUE INDEX IF NOT EXISTS {_V2_INDEX} "
            "ON agent_runs (conversation_id, idempotency_key)"
        )


def init_schema(bind: Engine) -> list[str]:
    """Create any missing tables, apply migrations and stamp the version."""
    from app.models import Base, SchemaVersion  # local import avoids cycles

    Base.metadata.create_all(bind)
    _migrate_v2(bind)

    with Session(bind) as session:
        existing = session.scalar(select(SchemaVersion).where(SchemaVersion.version == SCHEMA_VERSION))
        if existing is None:
            session.add(SchemaVersion(version=SCHEMA_VERSION))
            session.commit()

    return sorted(Base.metadata.tables)


def schema_version(bind: Engine) -> int:
    with bind.connect() as connection:
        row = connection.execute(text("SELECT MAX(version) FROM schema_version")).scalar()
    return int(row or 0)
