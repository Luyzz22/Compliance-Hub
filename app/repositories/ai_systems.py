from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai_system_models import AISystem, AISystemCreate, AISystemStatus, AISystemUpdate
from app.models_db import AISystemTable


class AISystemRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: AISystemTable) -> AISystem:
        return AISystem(
            id=row.id,
            tenant_id=row.tenant_id,
            name=row.name,
            description=row.description,
            business_unit=row.business_unit,
            risk_level=row.risk_level,
            ai_act_category=row.ai_act_category,
            gdpr_dpia_required=row.gdpr_dpia_required,
            owner_email=row.owner_email,
            human_oversight_enabled=row.human_oversight_enabled,
            environment=row.environment,
            business_purpose=row.business_purpose,
            criticality=row.criticality,
            data_sensitivity=row.data_sensitivity,
            has_incident_runbook=row.has_incident_runbook,
            has_supplier_risk_register=row.has_supplier_risk_register,
            has_backup_runbook=row.has_backup_runbook,
            status=row.status,
            intended_purpose=row.intended_purpose,
            training_data_provenance=row.training_data_provenance,
            fria_reference=row.fria_reference,
            provider_name=row.provider_name,
            deployer_name=row.deployer_name,
            provider_responsibilities=row.provider_responsibilities,
            deployer_responsibilities=row.deployer_responsibilities,
            pms_status=row.pms_status or "pending",
            pms_next_review_date=row.pms_next_review_date,
            pms_last_review_date=row.pms_last_review_date,
            created_at_utc=row.created_at_utc,
            updated_at_utc=row.updated_at_utc,
        )

    def get_by_id(self, tenant_id: str, aisystem_id: str) -> AISystem | None:
        stmt = select(AISystemTable).where(
            AISystemTable.tenant_id == tenant_id,
            AISystemTable.id == aisystem_id,
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        if row is None:
            return None
        return self._to_domain(row)

    def get_by_name(self, tenant_id: str, name: str) -> AISystem | None:
        stmt = (
            select(AISystemTable)
            .where(
                AISystemTable.tenant_id == tenant_id,
                AISystemTable.name == name,
            )
            .order_by(AISystemTable.created_at_utc.desc())
            .limit(1)
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        if row is None:
            return None
        return self._to_domain(row)

    def list_for_tenant(self, tenant_id: str) -> list[AISystem]:
        stmt = (
            select(AISystemTable)
            .where(AISystemTable.tenant_id == tenant_id)
            .order_by(AISystemTable.created_at_utc.desc())
        )
        rows = self._session.execute(stmt).scalars().all()
        return [self._to_domain(row) for row in rows]

    def compliance_summary_for_tenant(self, tenant_id: str) -> dict[str, object]:
        # Anzahl pro Risk Level
        risk_stmt = (
            select(AISystemTable.risk_level, func.count())
            .where(AISystemTable.tenant_id == tenant_id)
            .group_by(AISystemTable.risk_level)
        )
        risk_rows = self._session.execute(risk_stmt).all()
        by_risk_level = [
            {
                "risk_level": risk_level,
                "count": count,
            }
            for risk_level, count in risk_rows
        ]

        # Anzahl pro AI Act Category
        ai_act_stmt = (
            select(AISystemTable.ai_act_category, func.count())
            .where(AISystemTable.tenant_id == tenant_id)
            .group_by(AISystemTable.ai_act_category)
        )
        ai_act_rows = self._session.execute(ai_act_stmt).all()
        by_ai_act_category = [
            {
                "ai_act_category": category,
                "count": count,
            }
            for category, count in ai_act_rows
        ]

        # Anzahl pro Criticality
        criticality_stmt = (
            select(AISystemTable.criticality, func.count())
            .where(AISystemTable.tenant_id == tenant_id)
            .group_by(AISystemTable.criticality)
        )
        criticality_rows = self._session.execute(criticality_stmt).all()
        by_criticality = [
            {
                "criticality": criticality,
                "count": count,
            }
            for criticality, count in criticality_rows
        ]

        # Anzahl pro Data Sensitivity
        data_sensitivity_stmt = (
            select(AISystemTable.data_sensitivity, func.count())
            .where(AISystemTable.tenant_id == tenant_id)
            .group_by(AISystemTable.data_sensitivity)
        )
        data_sensitivity_rows = self._session.execute(data_sensitivity_stmt).all()
        by_data_sensitivity = [
            {
                "data_sensitivity": data_sensitivity,
                "count": count,
            }
            for data_sensitivity, count in data_sensitivity_rows
        ]

        total = sum(item["count"] for item in by_risk_level)

        return {
            "tenant_id": tenant_id,
            "total_systems": total,
            "by_risk_level": by_risk_level,
            "by_ai_act_category": by_ai_act_category,
            "by_criticality": by_criticality,
            "by_data_sensitivity": by_data_sensitivity,
        }

    def create(self, tenant_id: str, payload: AISystemCreate) -> AISystem:
        now = datetime.now()
        row = AISystemTable(
            id=payload.id,
            tenant_id=tenant_id,
            name=payload.name,
            description=payload.description,
            business_unit=payload.business_unit,
            risk_level=payload.risk_level,
            ai_act_category=payload.ai_act_category,
            gdpr_dpia_required=payload.gdpr_dpia_required,
            owner_email=payload.owner_email,
            human_oversight_enabled=payload.human_oversight_enabled,
            environment=payload.environment,
            business_purpose=payload.business_purpose,
            criticality=payload.criticality,
            data_sensitivity=payload.data_sensitivity,
            has_incident_runbook=payload.has_incident_runbook,
            has_supplier_risk_register=payload.has_supplier_risk_register,
            has_backup_runbook=payload.has_backup_runbook,
            status=AISystemStatus.draft,
            intended_purpose=payload.intended_purpose,
            training_data_provenance=payload.training_data_provenance,
            fria_reference=payload.fria_reference,
            provider_name=payload.provider_name,
            deployer_name=payload.deployer_name,
            provider_responsibilities=payload.provider_responsibilities,
            deployer_responsibilities=payload.deployer_responsibilities,
            created_at_utc=now,
            updated_at_utc=now,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def update(
        self,
        tenant_id: str,
        aisystem_id: str,
        payload: AISystemUpdate,
    ) -> AISystem:
        stmt = select(AISystemTable).where(
            AISystemTable.tenant_id == tenant_id,
            AISystemTable.id == aisystem_id,
        )
        row = self._session.execute(stmt).scalar_one()
        updates = payload.model_dump(exclude_unset=True)
        for field_name, value in updates.items():
            setattr(row, field_name, value)

        row.updated_at_utc = datetime.now(UTC)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)

    def update_status(
        self,
        tenant_id: str,
        aisystem_id: str,
        new_status: AISystemStatus,
    ) -> AISystem:
        stmt = select(AISystemTable).where(
            AISystemTable.tenant_id == tenant_id,
            AISystemTable.id == aisystem_id,
        )
        row = self._session.execute(stmt).scalar_one()
        row.status = new_status
        row.updated_at_utc = datetime.now(UTC)
        self._session.commit()
        self._session.refresh(row)
        return self._to_domain(row)
