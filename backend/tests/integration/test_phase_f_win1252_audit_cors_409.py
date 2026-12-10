"""
Phase F — WIN1252 Audit Encoding Compatibility, Audit Atomicity,
CORS Error Handling & HTTP 409 Duplicate Conflict Tests.

Uses strictly disposable PostgreSQL DBs on localhost:5433 (never `teleco_db`).
"""
from __future__ import annotations

import datetime
import uuid
from types import SimpleNamespace
from urllib.parse import urlparse

import asyncpg
import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from main import app
from src.application.dtos.comparison_dto import CreateComparisonDTO
from src.application.use_cases.comparisons.create_comparison import CreateComparisonUseCase
from src.application.use_cases.comparisons.delete_comparison import DeleteComparisonUseCase
from src.domain.entities.comparison import Comparison
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.infrastructure.config.settings import settings
from src.infrastructure.database.audit_encoding import (
    clear_encoding_cache,
    get_session_server_encoding,
    normalize_audit_message_for_encoding,
    prepare_audit_message,
)
from src.infrastructure.database.base import Base
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.presentation.api.dependencies import (
    get_calculate_comparison_use_case,
    get_create_comparison_use_case,
    get_delete_comparison_use_case,
    get_list_comparisons_use_case,
)

DISPOSABLE_WIN1252_DB = "phase_f_win1252_audit_test"


def _build_disposable_pg_urls() -> tuple[str, str]:
    parsed = urlparse(settings.DATABASE_URL)
    assert parsed.hostname in {"localhost", "127.0.0.1"}
    assert parsed.port == 5433
    base_asyncpg = settings.DATABASE_URL.rsplit("/", 1)[0]
    admin_raw = base_asyncpg.replace("postgresql+asyncpg://", "postgresql://") + "/postgres"
    disp_asyncpg = f"{base_asyncpg}/{DISPOSABLE_WIN1252_DB}"
    assert "teleco_db" not in disp_asyncpg
    return admin_raw, disp_asyncpg


# ------------------------------------------------------------------ #
# A. Unit Encoding Compatibility Tests                                #
# ------------------------------------------------------------------ #


def test_normalize_audit_message_preserves_spanish_and_replaces_arrows_on_win1252():
    msg = "Comparación creada: Español Ñandú ü ¿ok? | Período=2026-03-01 → 2026-04-01 ← rev"
    normalized = normalize_audit_message_for_encoding(msg, "WIN1252")
    assert "Comparación" in normalized
    assert "Español Ñandú ü ¿ok?" in normalized
    assert "Período=2026-03-01 -> 2026-04-01 <- rev" in normalized
    assert "→" not in normalized
    assert "←" not in normalized
    normalized.encode("cp1252")  # Must encode strictly without error


def test_normalize_audit_message_handles_unsupported_symbols_deterministically():
    msg = "Tol ≤ $1,00 ✅ 🚀 mixed ESPAÑOL"
    r1 = normalize_audit_message_for_encoding(msg, "WIN1252")
    r2 = normalize_audit_message_for_encoding(msg, "WIN1252")
    assert r1 == r2
    assert "Tol <= $1,00 [OK] [U+1F680] mixed ESPAÑOL" == r1
    r1.encode("cp1252")


def test_normalize_audit_message_keeps_utf8_verbatim():
    msg = "Comparación Español Ñandú | 2026-03-01 → 2026-04-01 🚀"
    assert normalize_audit_message_for_encoding(msg, "UTF8") == msg


# ------------------------------------------------------------------ #
# A & B. Real PostgreSQL WIN1252 Persistence & Audit Atomicity Tests  #
# ------------------------------------------------------------------ #


@pytest.mark.asyncio
async def test_real_postgres_win1252_creation_persists_spanish_and_enforces_audit_atomicity():
    clear_encoding_cache()
    admin_url, disp_async_url = _build_disposable_pg_urls()
    disp_engine = None
    try:
        admin_conn = await asyncpg.connect(admin_url)
        try:
            await admin_conn.execute(f"DROP DATABASE IF EXISTS {DISPOSABLE_WIN1252_DB} WITH (FORCE)")
            await admin_conn.execute(
                f"CREATE DATABASE {DISPOSABLE_WIN1252_DB} "
                "ENCODING 'WIN1252' "
                "LC_COLLATE = 'Spanish_Colombia.1252' "
                "LC_CTYPE = 'Spanish_Colombia.1252' "
                "TEMPLATE template0"
            )
        finally:
            await admin_conn.close()

        disp_engine = create_async_engine(disp_async_url, echo=False)
        async with disp_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        SessionMaker = async_sessionmaker(disp_engine, class_=AsyncSession, expire_on_commit=False)

        # 1. Runtime encoding detection + successful creation with Spanish + arrow '→'
        async with SessionMaker() as session:
            detected = await get_session_server_encoding(session)
            assert detected == "WIN1252"

            repo = ComparisonRepositoryImpl(session)
            uc = CreateComparisonUseCase(repo)
            created = await uc.execute(
                CreateComparisonDTO(
                    name="Validación Español Ñandú — Única",
                    provider=ProviderEnum.UFINET,
                    month_previous=datetime.date(2026, 3, 1),
                    month_current=datetime.date(2026, 4, 1),
                )
            )
            assert created.name == "Validación Español Ñandú — Única"

        # Verify persisted comparison & audit log independently
        async with SessionMaker() as verify_session:
            comp_row = (
                await verify_session.execute(
                    select(ComparisonModel).where(ComparisonModel.id == created.id)
                )
            ).scalar_one()
            # Business name preserved verbatim without lossy rewrite
            assert comp_row.name == "Validación Español Ñandú — Única"

            log_row = (
                await verify_session.execute(
                    select(ComparisonLogModel).where(
                        ComparisonLogModel.comparison_id == created.id
                    )
                )
            ).scalar_one()
            assert log_row.event_type == LogEventTypeEnum.COMPARISON_CREATED
            assert "Español Ñandú" in log_row.message
            assert "Período=2026-03-01 -> 2026-04-01" in log_row.message

        # 2. Failed audit persistence rolls back entire transaction (0 orphan comparisons)
        async with SessionMaker() as fail_session:
            repo = ComparisonRepositoryImpl(fail_session)
            bad_entity = Comparison(
                name="Atomic Rollback Test",
                provider=ProviderEnum.CW,
                month_previous=datetime.date(2026, 3, 1),
                month_current=datetime.date(2026, 4, 1),
                status=ComparisonStatusEnum.BORRADOR,
                version=1,
                is_deleted=False,
            )
            # Trigger check constraint failure on audit log (event_type too long > 100 chars)
            bad_log = ComparisonLogModel(
                id=uuid.uuid4(),
                comparison_id=bad_entity.id,
                event_type="X" * 150,
                severity="INFO",
                message=await prepare_audit_message(fail_session, "msg → ok"),
            )
            with pytest.raises(Exception):
                fail_session.add(repo._to_model(bad_entity))
                await fail_session.flush()
                fail_session.add(bad_log)
                await fail_session.commit()
            await fail_session.rollback()

            orphan = (
                await fail_session.execute(
                    select(ComparisonModel).where(ComparisonModel.id == bad_entity.id)
                )
            ).scalar_one_or_none()
            assert orphan is None
            cw_count = (
                await fail_session.execute(
                    select(func.count())
                    .select_from(ComparisonModel)
                    .where(ComparisonModel.provider == "CW")
                )
            ).scalar_one()
            assert cw_count == 0
    finally:
        clear_encoding_cache()
        if disp_engine is not None:
            await disp_engine.dispose()
        cleanup_conn = await asyncpg.connect(admin_url)
        try:
            await cleanup_conn.execute(f"DROP DATABASE IF EXISTS {DISPOSABLE_WIN1252_DB} WITH (FORCE)")
        finally:
            await cleanup_conn.close()


# ------------------------------------------------------------------ #
# B (Mocked) — Audit persistence error in repository rolls back      #
# ------------------------------------------------------------------ #


@pytest.mark.asyncio
async def test_create_with_audit_log_rolls_back_on_audit_prepare_error(db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch):
    async def _explode_prepare(*args, **kwargs):
        raise RuntimeError("Simulated audit encoding/persistence failure")

    monkeypatch.setattr(
        "src.infrastructure.repositories.comparison_repository_impl.prepare_audit_message",
        _explode_prepare,
    )
    repo = ComparisonRepositoryImpl(db_session)
    uc = CreateComparisonUseCase(repo)
    with pytest.raises(RuntimeError, match="Simulated audit"):
        await uc.execute(
            CreateComparisonDTO(
                name="Orphan Check",
                provider=ProviderEnum.UFINET,
                month_previous=datetime.date(2026, 3, 1),
                month_current=datetime.date(2026, 4, 1),
            )
        )

    total = (await db_session.execute(select(func.count()).select_from(ComparisonModel))).scalar_one()
    assert total == 0


# ------------------------------------------------------------------ #
# C. CORS Matrix Across OPTIONS, 200, 422, 409, Handled & Unhandled 500
# ------------------------------------------------------------------ #


@pytest.mark.asyncio
async def test_cors_headers_on_options_200_400_409_and_unhandled_500(db_session: AsyncSession):
    class _ExplodingCalculateUseCase:
        async def execute(self, comparison_id):
            raise RuntimeError("postgresql+asyncpg://postgres:secret@localhost:5433/teleco_db INTERNAL_BOOM")

    repo = ComparisonRepositoryImpl(db_session)
    app.dependency_overrides[get_create_comparison_use_case] = lambda: CreateComparisonUseCase(repo)
    app.dependency_overrides[get_calculate_comparison_use_case] = lambda: _ExplodingCalculateUseCase()

    allowed_origin = "http://localhost:3000"
    disallowed_origin = "https://evil.example.com"

    # Also test a temporary endpoint raising BaseException/Exception that escapes router directly
    temp_router = APIRouter()

    @temp_router.get("/__test_unhandled_500")
    async def _raise_boom():
        raise ValueError("RAW_SECRET_PATH C:\\secrets\\key.pem SELECT * FROM comparisons")

    app.include_router(temp_router)

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://test",
        ) as client:
            # 1. OPTIONS preflight
            r_opt = await client.options(
                "/api/v1/comparisons",
                headers={
                    "Origin": allowed_origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type",
                },
            )
            assert r_opt.status_code == 200
            assert r_opt.headers.get("access-control-allow-origin") == allowed_origin

            # 2. HTTP 201 + 200 on allowed origin
            r_201 = await client.post(
                "/api/v1/comparisons",
                headers={"Origin": allowed_origin},
                json={
                    "name": "CORS Prueba Español",
                    "provider": "CLARO_FIJO",
                    "month_previous": "2026-03-01",
                    "month_current": "2026-04-01",
                },
            )
            assert r_201.status_code == 201
            assert r_201.headers.get("access-control-allow-origin") == allowed_origin

            # 3. HTTP 422 validation error with CORS
            r_422 = await client.post(
                "/api/v1/comparisons",
                headers={"Origin": allowed_origin},
                json={"name": "Bad", "provider": "UNKNOWN"},
            )
            assert r_422.status_code == 422
            assert r_422.headers.get("access-control-allow-origin") == allowed_origin

            # 4. HTTP 400 (malformed JSON) with CORS
            r_400 = await client.post(
                "/api/v1/comparisons",
                headers={"Origin": allowed_origin, "Content-Type": "application/json"},
                content="{bad json",
            )
            assert r_400.status_code in (400, 422)
            assert r_400.headers.get("access-control-allow-origin") == allowed_origin

            # 5. HTTP 409 duplicate with CORS
            r_409 = await client.post(
                "/api/v1/comparisons",
                headers={"Origin": allowed_origin},
                json={
                    "name": "CORS Prueba Español",
                    "provider": "CLARO_FIJO",
                    "month_previous": "2026-03-01",
                    "month_current": "2026-04-01",
                },
            )
            assert r_409.status_code == 409
            assert r_409.headers.get("access-control-allow-origin") == allowed_origin

            # 6. Handled / endpoint 500 with CORS & masked body
            r_500_calc = await client.post(
                f"/api/v1/comparisons/{uuid.uuid4()}/calculate",
                headers={"Origin": allowed_origin},
            )
            assert r_500_calc.status_code == 500
            assert r_500_calc.headers.get("access-control-allow-origin") == allowed_origin
            assert "INTERNAL_BOOM" not in r_500_calc.text
            assert "postgres" not in r_500_calc.text

            # 7. Unhandled 500 escaping FastAPI router directly -> SafeServerErrorMiddleware inside CORSMiddleware
            r_500_unhandled = await client.get(
                "/__test_unhandled_500",
                headers={"Origin": allowed_origin},
            )
            assert r_500_unhandled.status_code == 500
            assert r_500_unhandled.headers.get("access-control-allow-origin") == allowed_origin
            assert r_500_unhandled.json() == {
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "Error interno del servidor.",
            }
            assert "RAW_SECRET_PATH" not in r_500_unhandled.text
            assert "SELECT *" not in r_500_unhandled.text

            # 8. Disallowed origin gets NO ACAO header even on 500 or 200
            r_evil = await client.get(
                "/__test_unhandled_500",
                headers={"Origin": disallowed_origin},
            )
            assert r_evil.status_code == 500
            assert r_evil.headers.get("access-control-allow-origin") is None
    finally:
        app.dependency_overrides.clear()
        app.router.routes = [
            r for r in app.router.routes if getattr(r, "path", None) != "/__test_unhandled_500"
        ]


# ------------------------------------------------------------------ #
# D. HTTP 409 Duplicate Protection Across All 4 Providers             #
# ------------------------------------------------------------------ #


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider",
    ["CLARO_FIJO", "CW", "MOVISTAR_FIJO", "UFINET"],
)
async def test_duplicate_comparison_409_contract_all_providers(db_session: AsyncSession, provider: str):
    repo = ComparisonRepositoryImpl(db_session)
    app.dependency_overrides[get_create_comparison_use_case] = lambda: CreateComparisonUseCase(repo)
    app.dependency_overrides[get_delete_comparison_use_case] = lambda: DeleteComparisonUseCase(repo)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            first = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": f"Primera {provider} Ene-Feb 2026",
                    "provider": provider,
                    "month_previous": "2026-01-01",
                    "month_current": "2026-02-01",
                },
            )
            assert first.status_code == 201
            created = first.json()

            # Duplicate attempt for same provider + period -> 409 with structured metadata
            dup = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": f"Duplicada {provider} Ene-Feb 2026",
                    "provider": provider,
                    "month_previous": "2026-01-01",
                    "month_current": "2026-02-01",
                },
            )
            assert dup.status_code == 409
            detail = dup.json()["detail"]
            assert detail["error_code"] == "DUPLICATE_ACTIVE_COMPARISON"
            assert detail["existing_comparison_id"] == created["id"]
            assert detail["existing_status"] == "BORRADOR"
            assert detail["existing_name"] == f"Primera {provider} Ene-Feb 2026"
            assert detail["provider"] == provider
            assert detail["month_previous"] == "2026-01-01"
            assert detail["month_current"] == "2026-02-01"

            # Different period for same provider remains independent
            diff_period = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": f"Otra {provider} Feb-Mar 2026",
                    "provider": provider,
                    "month_previous": "2026-02-01",
                    "month_current": "2026-03-01",
                },
            )
            assert diff_period.status_code == 201

            # Soft-deleting first comparison unlocks recreation of same period
            deleted = await client.delete(f"/api/v1/comparisons/{created['id']}")
            assert deleted.status_code == 204

            recreated = await client.post(
                "/api/v1/comparisons",
                json={
                    "name": f"Recreada {provider} Ene-Feb 2026",
                    "provider": provider,
                    "month_previous": "2026-01-01",
                    "month_current": "2026-02-01",
                },
            )
            assert recreated.status_code == 201
    finally:
        app.dependency_overrides.clear()
