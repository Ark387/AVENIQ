"""Create the AVENIQ SQLite schema.

Usage:
    .venv/Scripts/python.exe scripts/init_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db.init_db import SCHEMA_VERSION, init_schema  # noqa: E402
from app.db.session import engine  # noqa: E402


def main() -> None:
    tables = init_schema(engine)
    engine.dispose()
    print(f"AVENIQ schema v{SCHEMA_VERSION} ready: {len(tables)} tables")
    for table in tables:
        print(f"  - {table}")


if __name__ == "__main__":
    main()
