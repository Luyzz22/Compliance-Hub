"""Governance facts round-trip through the tenant API and drive current policy reports."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import engine
from app.db_migrations.migrations.m20261130_add_ai_system_governance_fields import MIGRATION_ID
from app.main import app

client = TestClient(app)


def headers(tenant="governance-migration-a"):
    return {"x-api-key": "test-api-key", "x-tenant-id": tenant, "x-opa-user-role": "contributor"}


def create(**overrides):
    payload = {
        "id": f"governance-{uuid4().hex}",
        "name": "Synthetic governance system",
        "description": "Test fixture",
        "business_unit": "QA",
        "risk_level": "high",
        "ai_act_category": "high_risk",
        "gdpr_dpia_required": True,
        "owner_email": "owner@example.invalid",
        "human_oversight_enabled": True,
        "environment": "production",
        "business_purpose": "Inspect synthetic quality data",
        "has_incident_runbook": True,
        "has_supplier_risk_register": True,
        "has_backup_runbook": True,
    }
    payload.update(overrides)
    response = client.post("/api/v1/ai-systems", json=payload, headers=headers())
    assert response.status_code == 200, response.text
    return response.json()


def report_rules(system_id):
    response = client.get(f"/api/v1/ai-systems/{system_id}/policy-report", headers=headers())
    assert response.status_code == 200, response.text
    return {violation["rule_id"] for violation in response.json()["violations"]}


@pytest.mark.parametrize("oversight,expected", [(True, False), (False, True), (None, True)])
def test_high_risk_requires_explicit_oversight(oversight, expected):
    system = create(human_oversight_enabled=oversight)
    assert system["human_oversight_enabled"] is oversight
    assert ("high-risk-without-human-oversight" in report_rules(system["id"])) is expected


def test_unknown_oversight_does_not_flag_low_risk_systems():
    system = create(risk_level="low", human_oversight_enabled=None)
    assert "high-risk-without-human-oversight" not in report_rules(system["id"])


@pytest.mark.parametrize("owner", [None, "", " \t "])
def test_production_owner_is_required_after_environment_normalization(owner):
    system = create(environment=" Production ", owner_email=owner)
    assert system["environment"] == "production"
    assert "production-without-owner" in report_rules(system["id"])


@pytest.mark.parametrize("environment", [None, "development", "staging"])
def test_owner_rule_is_scoped_to_production(environment):
    system = create(environment=environment, owner_email=None)
    assert "production-without-owner" not in report_rules(system["id"])


@pytest.mark.parametrize("purpose", [None, "", " \n\t "])
def test_blank_business_purpose_requires_documentation(purpose):
    system = create(business_purpose=purpose)
    assert "missing-business-purpose" in report_rules(system["id"])


def test_fields_round_trip_patch_clear_and_tenant_isolation():
    system = create()
    url = f"/api/v1/ai-systems/{system['id']}"
    assert not report_rules(system["id"])
    update = {
        "human_oversight_enabled": False,
        "environment": " STAGING ",
        "business_purpose": "Updated purpose",
    }
    response = client.patch(url, json=update, headers=headers())
    assert response.status_code == 200, response.text
    listing = client.get("/api/v1/ai-systems", headers=headers())
    assert listing.status_code == 200
    read = next(row for row in listing.json() if row["id"] == system["id"])
    assert read["environment"] == "staging"
    assert read["human_oversight_enabled"] is False
    assert read["business_purpose"] == "Updated purpose"
    # Unrelated patches preserve all omitted governance facts.
    response = client.patch(url, json={"name": "Renamed"}, headers=headers())
    assert response.status_code == 200
    assert response.json()["business_purpose"] == "Updated purpose"
    other_tenant = client.get("/api/v1/ai-systems", headers=headers("governance-migration-b"))
    assert other_tenant.status_code == 200
    assert all(row["id"] != system["id"] for row in other_tenant.json())
    assert (
        client.patch(
            url, json={"business_purpose": "Forbidden"}, headers=headers("governance-migration-b")
        ).status_code
        == 404
    )
    assert (
        client.get(url + "/policy-report", headers=headers("governance-migration-b")).status_code
        == 404
    )
    cleared = {"human_oversight_enabled": None, "environment": None, "business_purpose": None}
    response = client.patch(url, json=cleared, headers=headers())
    assert response.status_code == 200, response.text
    assert all(response.json()[key] is None for key in cleared)
    assert {"high-risk-without-human-oversight", "missing-business-purpose"} <= report_rules(
        system["id"]
    )


def test_repeated_evaluation_is_idempotent_and_current_report_reflects_remediation():
    system = create(human_oversight_enabled=False, business_purpose=None, owner_email=None)
    url = f"/api/v1/ai-systems/{system['id']}"
    expected = {
        "high-risk-without-human-oversight",
        "production-without-owner",
        "missing-business-purpose",
    }
    assert report_rules(system["id"]) == expected
    for _ in range(3):
        assert report_rules(system["id"]) == expected
    violations = client.get(url + "/violations", headers=headers()).json()
    assert len(violations) == len(expected)
    response = client.patch(
        url,
        json={
            "human_oversight_enabled": True,
            "owner_email": "owner@example.invalid",
            "business_purpose": "Documented purpose",
        },
        headers=headers(),
    )
    assert response.status_code == 200
    assert not report_rules(system["id"])


def test_environment_length_is_validated_before_database_write():
    system = create()
    url = f"/api/v1/ai-systems/{system['id']}"
    assert client.patch(url, json={"environment": "x" * 65}, headers=headers()).status_code == 422
    read = client.get(url + "/policy-report", headers=headers())
    assert read.status_code == 200
    assert read.json()["ai_system"]["environment"] == "production"


def test_fresh_schema_backfills_governance_migration_ledger():
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM schema_migrations WHERE id = :migration"),
                {"migration": MIGRATION_ID},
            ).scalar_one()
            == 1
        )
