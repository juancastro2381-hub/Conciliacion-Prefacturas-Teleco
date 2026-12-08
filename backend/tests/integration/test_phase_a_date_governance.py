"""
Tests de integración para Fase A — Gobernanza de fechas, duplicados activos y log COMPARISON_CREATED.
"""
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from main import app
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.application.use_cases.comparisons.create_comparison import CreateComparisonUseCase
from src.application.use_cases.comparisons.delete_comparison import DeleteComparisonUseCase
from src.presentation.api.dependencies import (
    get_create_comparison_use_case,
    get_delete_comparison_use_case,
)


@pytest.mark.asyncio
async def test_create_comparison_auto_derives_previous_month_and_writes_audit_log(db_session: AsyncSession):
    repo = ComparisonRepositoryImpl(db_session)
    app.dependency_overrides[get_create_comparison_use_case] = lambda: CreateComparisonUseCase(repo)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": "  Claro Fijo Enero 2026  ",
                    "provider": "CLARO_FIJO",
                    "month_current": "2026-01-01",
                },
            )
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["name"] == "Claro Fijo Enero 2026"
        assert data["month_previous"] == "2025-12-01"
        assert data["month_current"] == "2026-01-01"
        assert data["status"] == "BORRADOR"

        logs_res = await db_session.execute(
            select(ComparisonLogModel).where(
                ComparisonLogModel.comparison_id == uuid.UUID(data["id"])
            )
        )
        logs = list(logs_res.scalars().all())
        assert len(logs) == 1
        assert logs[0].event_type == LogEventTypeEnum.COMPARISON_CREATED
        assert "BORRADOR" in logs[0].message
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        # Día distinto de 1
        {"name": "Dia invalido", "provider": "CW", "month_previous": "2026-03-02", "month_current": "2026-04-01"},
        {"name": "Dia fin mes", "provider": "CW", "month_previous": "2026-03-01", "month_current": "2026-04-30"},
        # Meses no consecutivos (brecha de varios meses)
        {"name": "Brecha", "provider": "CW", "month_previous": "2025-04-01", "month_current": "2026-03-01"},
        # Cruce Dic 2024 -> Ene 2026 (no consecutivo)
        {"name": "Cruce falso", "provider": "CW", "month_previous": "2024-12-01", "month_current": "2026-01-01"},
        # Rango invertido
        {"name": "Invertido", "provider": "CW", "month_previous": "2026-05-01", "month_current": "2026-04-01"},
        # Período futuro
        {"name": "Futuro 2027", "provider": "CW", "month_previous": "2027-04-01", "month_current": "2027-05-01"},
        {"name": "Futuro 2099", "provider": "CW", "month_current": "2099-02-01"},
    ],
)
async def test_create_comparison_rejects_invalid_and_future_periods(db_session: AsyncSession, payload: dict):
    repo = ComparisonRepositoryImpl(db_session)
    app.dependency_overrides[get_create_comparison_use_case] = lambda: CreateComparisonUseCase(repo)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/v1/comparisons", json=payload)
        assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}: {resp.text}"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_duplicate_active_comparison_blocked_and_allowed_after_soft_delete(db_session: AsyncSession):
    repo = ComparisonRepositoryImpl(db_session)
    app.dependency_overrides[get_create_comparison_use_case] = lambda: CreateComparisonUseCase(repo)
    app.dependency_overrides[get_delete_comparison_use_case] = lambda: DeleteComparisonUseCase(repo)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            first = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": "C&W Febrero - Marzo 2026",
                    "provider": "CW",
                    "month_previous": "2026-02-01",
                    "month_current": "2026-03-01",
                },
            )
            assert first.status_code == 201
            first_id = first.json()["id"]

            dup = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": "C&W Febrero - Marzo 2026 Duplicada",
                    "provider": "CW",
                    "month_previous": "2026-02-01",
                    "month_current": "2026-03-01",
                },
            )
            assert dup.status_code == 409
            detail = dup.json()["detail"]
            assert detail["error_code"] == "DUPLICATE_ACTIVE_COMPARISON"
            assert detail["existing_comparison_id"] == first_id

            # Otro proveedor para el mismo período sí debe permitirse
            other_prov = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": "Ufinet Febrero - Marzo 2026",
                    "provider": "UFINET",
                    "month_previous": "2026-02-01",
                    "month_current": "2026-03-01",
                },
            )
            assert other_prov.status_code == 201

            # Soft-delete del borrador permite volver a crear el mismo proveedor+período
            del_resp = await client.delete(f"/api/v1/comparisons/{first_id}")
            assert del_resp.status_code == 204

            recreated = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": "C&W Febrero - Marzo 2026 Reintento",
                    "provider": "CW",
                    "month_current": "2026-03-01",
                },
            )
            assert recreated.status_code == 201
    finally:
        app.dependency_overrides.clear()
