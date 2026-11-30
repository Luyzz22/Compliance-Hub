"""The same additive upgrade contract runs on SQLite and a disposable PostgreSQL schema."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, text

from app.db_migrations.migrations import m20261130_add_ai_system_governance_fields as migration


@pytest.fixture(params=["sqlite", "postgres"])
def migration_engine(request, tmp_path):
    if request.param == "sqlite":
        engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'legacy.db'}")
        yield engine
        engine.dispose()
        return
    url = os.environ.get("COMPLIANCEHUB_MIGRATION_TEST_PG_URL")
    if not url:
        pytest.skip("PostgreSQL migration contract runs in its dedicated CI job")
    admin = create_engine(url)
    schema = f"test_governance_{uuid4().hex}"
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def test_missing_table_is_not_claimed_as_migrated(migration_engine):
    assert not migration.apply(migration_engine)
    assert not migration.satisfied(migration_engine)


@pytest.mark.parametrize("already_present", [False, True])
def test_upgrade_is_additive_nullable_and_idempotent(migration_engine, already_present):
    engine = migration_engine
    with engine.begin() as connection:
        extra = ", business_purpose TEXT" if already_present else ""
        connection.execute(
            text(
                "CREATE TABLE ai_systems (id VARCHAR(255) PRIMARY KEY, "
                "tenant_id VARCHAR(255) NOT NULL, name TEXT NOT NULL" + extra + ")"
            )
        )
        connection.execute(
            text(
                "INSERT INTO ai_systems (id, tenant_id, name) VALUES "
                "('a', 'tenant-a', 'Existing A'), ('b', 'tenant-b', 'Existing B')"
            )
        )
        if already_present:
            connection.execute(
                text("UPDATE ai_systems SET business_purpose = 'Keep this evidence' WHERE id = 'a'")
            )
    assert not migration.satisfied(engine)
    assert migration.apply(engine)
    assert migration.satisfied(engine)
    assert not migration.apply(engine)
    columns = {column["name"]: column for column in inspect(engine).get_columns("ai_systems")}
    for name in ("human_oversight_enabled", "environment", "business_purpose"):
        assert columns[name]["nullable"]
    assert columns["environment"]["type"].length == 64
    with engine.begin() as connection:
        original = connection.execute(
            text(
                "SELECT id, tenant_id, name, human_oversight_enabled, environment, "
                "business_purpose FROM ai_systems ORDER BY id"
            )
        ).all()
        assert original[0] == (
            "a",
            "tenant-a",
            "Existing A",
            None,
            None,
            "Keep this evidence" if already_present else None,
        )
        assert original[1] == ("b", "tenant-b", "Existing B", None, None, None)
        connection.execute(
            text(
                "UPDATE ai_systems SET human_oversight_enabled = :oversight, "
                "environment = :environment, business_purpose = :purpose "
                "WHERE id = :id AND tenant_id = :tenant"
            ),
            {
                "oversight": True,
                "environment": "production",
                "purpose": "Synthetic QA",
                "id": "a",
                "tenant": "tenant-a",
            },
        )
        assert connection.execute(
            text("SELECT human_oversight_enabled FROM ai_systems WHERE id = 'a'")
        ).scalar_one()
        assert (
            connection.execute(
                text("SELECT human_oversight_enabled FROM ai_systems WHERE id = 'b'")
            ).scalar_one()
            is None
        )
    assert not migration.apply(engine)
