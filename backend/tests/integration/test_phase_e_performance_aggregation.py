"""Integration tests for Phase E: lightweight list mode & Control Center dashboard aggregation."""
from __future__ import annotations

import datetime
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from main import app
from src.application.use_cases.comparisons.get_dashboard_summary import GetDashboardSummaryUseCase
from src.application.use_cases.comparisons.list_comparisons import ListComparisonsUseCase
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.infrastructure.database.base import Base
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.presentation.api.dependencies import (
    get_dashboard_summary_use_case,
    get_list_comparisons_use_case,
)


async def _make_sqlite_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    return engine, session_factory


@pytest.mark.asyncio
async def test_dashboard_summary_and_lightweight_list_exclude_deleted_and_trace_blobs():
    engine, session_factory = await _make_sqlite_session()
    try:
        async with session_factory() as session:
            active_done = ComparisonModel(
                id=uuid.uuid4(),
                name="Claro Marzo-Abril 2026",
                provider=ProviderEnum.CLARO_FIJO.value,
                month_previous=datetime.date(2026, 3, 1),
                month_current=datetime.date(2026, 4, 1),
                status=ComparisonStatusEnum.COMPLETADA.value,
                version=1,
                is_deleted=False,
                results={
                    "DATOS": {
                        "status": "PASS",
                        "contraprestacion": 100000.0,
                        "diferencia": 5000.0,
                        "resultado_final": 5000.0,
                        "marzo": {"activaciones": [{"dia": 5, "valor": 5000.0}], "cancelaciones": []},
                        "trace": {"deep": "trace_payload"},
                    },
                    "VOZ": {
                        "status": "FAIL",
                        "contraprestacion": 50000.0,
                        "diferencia": 12000.0,
                        "resultado_final": 2000.0,
                    },
                    "_snapshot": {"engine_version": "1.2.0"},
                    "_trace": {"huge": "internal"},
                },
            )
            active_draft = ComparisonModel(
                id=uuid.uuid4(),
                name="Ufinet Borrador Mayo 2026",
                provider=ProviderEnum.UFINET.value,
                month_previous=datetime.date(2026, 4, 1),
                month_current=datetime.date(2026, 5, 1),
                status=ComparisonStatusEnum.BORRADOR.value,
                version=1,
                is_deleted=False,
            )
            deleted_done = ComparisonModel(
                id=uuid.uuid4(),
                name="Soft Deleted Ignored",
                provider=ProviderEnum.CW.value,
                month_previous=datetime.date(2026, 2, 1),
                month_current=datetime.date(2026, 3, 1),
                status=ComparisonStatusEnum.COMPLETADA.value,
                version=1,
                is_deleted=True,
                results={"FIBRA": {"status": "PASS", "contraprestacion": 999999.0}},
            )
            session.add_all([active_done, active_draft, deleted_done])
            await session.commit()

            repo = ComparisonRepositoryImpl(session)
            app.dependency_overrides[get_list_comparisons_use_case] = lambda: ListComparisonsUseCase(repo)
            app.dependency_overrides[get_dashboard_summary_use_case] = lambda: GetDashboardSummaryUseCase(session)
            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    # 1. Dashboard summary single request aggregates accurately
                    r_dash = await client.get("/api/v1/comparisons/dashboard-summary")
                    assert r_dash.status_code == 200
                    body = r_dash.json()
                    assert body["total_count"] == 2
                    assert body["status_counts"]["COMPLETADA"] == 1
                    assert body["status_counts"]["BORRADOR"] == 1
                    assert body["kpis"]["pass_count"] == 1
                    assert body["kpis"]["fail_count"] == 1
                    assert body["kpis"]["unique_providers_count"] == 1
                    assert body["kpis"]["unique_services_count"] == 2
                    assert body["kpis"]["total_conciliated_value"] == 150000.0
                    assert body["kpis"]["valor_reclamable"] == 10000.0

                    # No _snapshot, _trace, or raw detail trace payload shipped
                    assert "trace_payload" not in r_dash.text
                    assert "_snapshot" not in r_dash.text

                    # 2. Lightweight list endpoint with include_results=false
                    r_list = await client.get("/api/v1/comparisons?page=1&size=500&include_results=false")
                    assert r_list.status_code == 200
                    list_body = r_list.json()
                    assert list_body["total"] == 2
                    assert all(item["results"] is None for item in list_body["items"])
            finally:
                app.dependency_overrides.clear()
    finally:
        await engine.dispose()
