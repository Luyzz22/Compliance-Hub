"""Add nullable governance facts without inventing values for existing systems."""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

MIGRATION_ID = "20261130_add_ai_system_governance_fields"
DISPLAY_NAME = "add_ai_system_governance_fields"
_COLUMNS = {
    "human_oversight_enabled": "BOOLEAN",
    "environment": "VARCHAR(64)",
    "business_purpose": "TEXT",
}


def satisfied(engine: Engine) -> bool:
    inspector = inspect(engine)
    if not inspector.has_table("ai_systems"):
        return False
    return _COLUMNS.keys() <= {column["name"] for column in inspector.get_columns("ai_systems")}


def apply(engine: Engine) -> bool:
    """Upgrade full or partially migrated SQLite/PostgreSQL schemas additively.

    Unknown oversight remains NULL, distinct from explicitly disabled (false).
    Inspection uses the same transaction as the DDL so PostgreSQL sees each
    added column; no connection pool or uncommitted-schema visibility race.
    """
    changed = False
    with engine.begin() as connection:
        inspector = inspect(connection)
        if not inspector.has_table("ai_systems"):
            return False
        existing = {column["name"] for column in inspector.get_columns("ai_systems")}
        for column, ddl in _COLUMNS.items():
            if column not in existing:
                connection.execute(text(f"ALTER TABLE ai_systems ADD COLUMN {column} {ddl}"))
                changed = True
    return changed
