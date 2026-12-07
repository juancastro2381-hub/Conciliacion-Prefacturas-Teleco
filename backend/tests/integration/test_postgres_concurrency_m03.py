"""
M-03 — Real PostgreSQL Two-Connection Row-Lock Concurrency Integration Test.

SAFETY INVARIANTS:
- Connects ONLY to dedicated disposable database `teleco_concurrency_test` on localhost:5433.
- NEVER creates, alters, drops, writes, or touches operational `teleco_db`.
- Enforces mandatory `assert_disposable_db()` before any test DDL/DML.
"""
import asyncio
import datetime
import uuid
from urllib.parse import urlparse

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from main import app
from src.application.use_cases.comparisons.calculate_comparison import CalculateComparisonUseCase
from src.application.use_cases.comparisons.delete_comparison import DeleteComparisonUseCase
from src.application.use_cases.comparisons.upload_comparison_file import UploadComparisonFileUseCase
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.exceptions.revalidation_exceptions import (
    ComparisonProcessingLockedError,
    HistoricalComparisonLockedError,
)
from src.domain.services.comparison_lifecycle_policy import (
    is_db_lock_not_available_error,
    lock_and_load_active_comparison,
)
from src.infrastructure.config.settings import settings
from src.infrastructure.database.base import Base
from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel  # noqa: F401
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel  # noqa: F401
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel  # noqa: F401
from src.infrastructure.database.models.cost_center_model import CostCenterModel  # noqa: F401
from src.infrastructure.database.models.inventory_snapshot_item_model import InventorySnapshotItemModel  # noqa: F401
from src.infrastructure.database.models.inventory_snapshot_model import InventorySnapshotModel  # noqa: F401
from src.infrastructure.database.models.master_catalog_model import MasterCatalogModel  # noqa: F401
from src.infrastructure.database.models.site_model import SiteModel  # noqa: F401
from src.infrastructure.database.models.telecom_line_model import TelecomLineModel  # noqa: F401
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel  # noqa: F401
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.presentation.api.dependencies import (
    get_calculate_comparison_use_case,
    get_delete_comparison_use_case,
    get_upload_comparison_file_use_case,
)

DISPOSABLE_DB_NAME = "teleco_concurrency_test"


def _build_urls() -> tuple[str, str, str]:
    parsed = urlparse(settings.DATABASE_URL)
    assert parsed.hostname in {"localhost", "127.0.0.1"}, f"Unexpected host: {parsed.hostname}"
    assert parsed.port == 5433, f"Refusing non-5433 PostgreSQL port: {parsed.port}"
    assert parsed.path == "/teleco_db", f"Unexpected configured operational DB path: {parsed.path}"

    base_asyncpg = settings.DATABASE_URL.rsplit("/", 1)[0]
    admin_raw = base_asyncpg.replace("postgresql+asyncpg://", "postgresql://") + "/postgres"
    test_sa_url = f"{base_asyncpg}/{DISPOSABLE_DB_NAME}"
    return admin_raw, test_sa_url, DISPOSABLE_DB_NAME


async def assert_disposable_db(session: AsyncSession) -> str:
    db_name = (await session.execute(text("SELECT current_database()"))).scalar_one()
    assert db_name == DISPOSABLE_DB_NAME, f"ABORTED: expected {DISPOSABLE_DB_NAME}, got {db_name!r}"
    assert db_name != "teleco_db", "SAFETY ABORT: connected to operational teleco_db"
    return db_name


@pytest.mark.asyncio
async def test_m03_real_postgres_two_connection_nowait_concurrency_and_55p03():
    admin_raw_url, test_sa_url, db_name = _build_urls()

    admin_conn = await asyncpg.connect(admin_raw_url)
    try:
        # Prepare clean disposable database strictly named teleco_concurrency_test
        await admin_conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        await admin_conn.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        await admin_conn.close()

    engine_a = create_async_engine(test_sa_url, echo=False, pool_size=2, max_overflow=0)
    engine_b = create_async_engine(test_sa_url, echo=False, pool_size=2, max_overflow=0)
    maker_a = async_sessionmaker(bind=engine_a, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    maker_b = async_sessionmaker(bind=engine_b, class_=AsyncSession, expire_on_commit=False, autoflush=False)

    try:
        async with engine_a.begin() as conn:
            curr_db = await conn.scalar(text("SELECT current_database()"))
            assert curr_db == DISPOSABLE_DB_NAME
            pg_version = await conn.scalar(text("SELECT version()"))
            await conn.run_sync(Base.metadata.create_all)

        # Seed two isolated comparison rows inside teleco_concurrency_test
        borrador_id = uuid.uuid4()
        completed_id = uuid.uuid4()
        async with maker_a() as seed_session:
            await assert_disposable_db(seed_session)
            seed_session.add_all(
                [
                    ComparisonModel(
                        id=borrador_id,
                        name="M-03 Concurrency Probe BORRADOR",
                        provider=ProviderEnum.CLARO_FIJO.value,
                        month_previous=datetime.date(2026, 3, 1),
                        month_current=datetime.date(2026, 4, 1),
                        status=ComparisonStatusEnum.BORRADOR.value,
                        version=1,
                        is_deleted=False,
                    ),
                    ComparisonModel(
                        id=completed_id,
                        name="M-03 Protected Probe COMPLETADA",
                        provider=ProviderEnum.UFINET.value,
                        month_previous=datetime.date(2026, 8, 1),
                        month_current=datetime.date(2026, 9, 1),
                        status=ComparisonStatusEnum.COMPLETADA.value,
                        results={"07 UNIDADES DE RACK": {"status": "PASS", "resultado_final": 432692.77}},
                        version=1,
                        is_deleted=False,
                    ),
                ]
            )
            await seed_session.commit()

        # Open two genuinely independent PostgreSQL sessions/connections
        async with maker_a() as session_a, maker_b() as session_b:
            db_a = await assert_disposable_db(session_a)
            db_b = await assert_disposable_db(session_b)
            pid_a = await session_a.scalar(text("SELECT pg_backend_pid()"))
            pid_b = await session_b.scalar(text("SELECT pg_backend_pid()"))
            assert pid_a != pid_b, f"Expected two distinct PostgreSQL backend PIDs, got {pid_a} == {pid_b}"
            await session_a.commit()
            await session_b.commit()

            print(
                f"\n[M-03 REAL PG EVIDENCE] db_a={db_a} (pid={pid_a}) | db_b={db_b} (pid={pid_b}) | "
                f"driver=asyncpg {asyncpg.__version__} | server={pg_version}"
            )

            # 1. Connection A acquires exclusive SELECT ... FOR UPDATE NOWAIT row lock
            locked_by_a = await lock_and_load_active_comparison(session_a, borrador_id, operation="recalculation")
            assert locked_by_a is not None
            assert session_a.in_transaction()

            # 2a. Raw Connection B attempt must fail immediately with PostgreSQL SQLSTATE 55P03
            with pytest.raises(DBAPIError) as raw_exc:
                await session_b.execute(
                    text("SELECT id FROM comparisons WHERE id = :cid FOR UPDATE NOWAIT"),
                    {"cid": borrador_id},
                )
            assert is_db_lock_not_available_error(raw_exc.value)
            # Confirm underlying asyncpg LockNotAvailableError carries SQLSTATE 55P03
            orig_cause = getattr(raw_exc.value.orig, "__cause__", raw_exc.value.orig)
            assert getattr(orig_cause, "sqlstate", None) == "55P03"
            assert isinstance(orig_cause, asyncpg.exceptions.LockNotAvailableError)
            await session_b.rollback()
            assert not session_b.in_transaction()

            # 2b. Application lock_and_load_active_comparison on Connection B translates 55P03 -> ComparisonProcessingLockedError and rolls back cleanly
            with pytest.raises(ComparisonProcessingLockedError) as exc_b:
                await lock_and_load_active_comparison(session_b, borrador_id, operation="file_upload")
            assert exc_b.value.error_code == "COMPARISON_PROCESSING_LOCKED"
            assert not session_b.in_transaction()

            # 2c. FastAPI endpoints backed by independent Connection B return HTTP 409 CONFLICT while Connection A holds row lock
            app.dependency_overrides[get_calculate_comparison_use_case] = lambda: CalculateComparisonUseCase(session_b)
            app.dependency_overrides[get_delete_comparison_use_case] = lambda: DeleteComparisonUseCase(
                ComparisonRepositoryImpl(session_b)
            )
            app.dependency_overrides[get_upload_comparison_file_use_case] = lambda: UploadComparisonFileUseCase(session_b)
            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    r_calc = await client.post(f"/api/v1/comparisons/{borrador_id}/calculate")
                    assert r_calc.status_code == 409
                    assert r_calc.json()["detail"]["error_code"] == "COMPARISON_PROCESSING_LOCKED"
                    assert not session_b.in_transaction()

                    r_del = await client.delete(f"/api/v1/comparisons/{borrador_id}")
                    assert r_del.status_code == 409
                    assert r_del.json()["detail"]["error_code"] == "COMPARISON_PROCESSING_LOCKED"
                    assert not session_b.in_transaction()
            finally:
                app.dependency_overrides.clear()

            # 3. Connection A commits and releases row lock
            await session_a.commit()
            assert not session_a.in_transaction()

            # 4. Subsequent Connection B operation acquires lock cleanly
            locked_by_b = await lock_and_load_active_comparison(session_b, borrador_id, operation="soft_delete")
            assert locked_by_b is not None
            await session_b.rollback()
            assert not session_b.in_transaction()

            # 5. Verify M-02 on real PostgreSQL: policy rejection on COMPLETADA releases Connection A lock immediately
            with pytest.raises(HistoricalComparisonLockedError):
                await CalculateComparisonUseCase(session_a).execute(completed_id)
            assert not session_a.in_transaction()

            with pytest.raises(HistoricalComparisonLockedError):
                await ComparisonRepositoryImpl(session_b).soft_delete(completed_id)
            assert not session_b.in_transaction()

    finally:
        await engine_a.dispose()
        await engine_b.dispose()
        cleanup_conn = await asyncpg.connect(admin_raw_url)
        try:
            await cleanup_conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
            remaining = [
                r["datname"]
                for r in await cleanup_conn.fetch(
                    "SELECT datname FROM pg_database WHERE datname = $1", db_name
                )
            ]
            assert remaining == [], f"Disposable DB {db_name} was not cleaned up"
        finally:
            await cleanup_conn.close()
