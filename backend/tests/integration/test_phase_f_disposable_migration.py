"""
Phase F — Alembic Migration Upgrade/Downgrade & Constraint Verification
against a STRICTLY DISPOSABLE PostgreSQL database on localhost:5433.

NEVER connects to or mutates operational `teleco_db`.
"""
from __future__ import annotations

import datetime
import uuid
from pathlib import Path
from urllib.parse import urlparse

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.infrastructure.config.settings import settings

DISPOSABLE_DB_NAME = "teleco_phase_f_migration_test"


def _build_urls() -> tuple[str, str]:
    parsed = urlparse(settings.DATABASE_URL)
    assert parsed.hostname in {"localhost", "127.0.0.1"}, f"Unexpected host: {parsed.hostname}"
    assert parsed.port == 5433, f"Refusing non-5433 PostgreSQL port: {parsed.port}"
    assert parsed.path == "/teleco_db", f"Unexpected configured operational DB path: {parsed.path}"

    base_asyncpg = settings.DATABASE_URL.rsplit("/", 1)[0]
    admin_raw = base_asyncpg.replace("postgresql+asyncpg://", "postgresql://") + "/postgres"
    disp_asyncpg = f"{base_asyncpg}/{DISPOSABLE_DB_NAME}"
    assert disp_asyncpg.endswith(f"/{DISPOSABLE_DB_NAME}") and "teleco_db" not in disp_asyncpg
    return admin_raw, disp_asyncpg


@pytest.mark.asyncio
async def test_phase_f_alembic_upgrade_downgrade_and_constraints_on_disposable_pg(
    monkeypatch: pytest.MonkeyPatch,
):
    admin_url, disp_async_url = _build_urls()
    try:
        conn = await asyncpg.connect(admin_url)
    except Exception as exc:
        pytest.skip(f"PostgreSQL localhost:5433 unavailable for disposable Phase F check: {exc}")

    try:
        await conn.execute(
            f"""
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = '{DISPOSABLE_DB_NAME}' AND pid <> pg_backend_pid()
            """
        )
        await conn.execute(f"DROP DATABASE IF EXISTS {DISPOSABLE_DB_NAME}")
        await conn.execute(f"CREATE DATABASE {DISPOSABLE_DB_NAME} ENCODING 'UTF8' TEMPLATE template0")
    finally:
        await conn.close()

    backend_dir = Path(__file__).resolve().parents[2]
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", disp_async_url)
    monkeypatch.setattr(settings, "DATABASE_URL", disp_async_url)
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", disp_async_url)
    cfg.attributes["sqlalchemy_url"] = disp_async_url

    engine = create_async_engine(disp_async_url, echo=False)
    try:
        # 1. Upgrade full chain cleanly to head (d4f1a2b3c901)
        import asyncio

        await asyncio.to_thread(command.upgrade, cfg, "head")

        async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
        async with async_session() as s:
            ver = (await s.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
            assert ver == "d4f1a2b3c901"

            # Verify indexes created
            idx_names = {
                row[0]
                for row in (
                    await s.execute(
                        text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
                    )
                ).fetchall()
            }
            assert "ix_comparisons_active_created_at" in idx_names
            assert "ix_comparisons_active_provider_period" in idx_names
            assert "ix_uploaded_files_comp_type" in idx_names
            assert "ix_comparison_logs_comp_created" in idx_names
            assert "ix_annual_tariff_provider_year" in idx_names

            # 2. CHECK NOT VALID rejects invalid day != 1 and inverted range on new INSERTs
            with pytest.raises(IntegrityError):
                await s.execute(
                    text(
                        "INSERT INTO comparisons (id, name, provider, month_previous, month_current, status, version, is_deleted) "
                        "VALUES (:id, 'Bad Day', 'CLARO_FIJO', :mp, :mc, 'BORRADOR', 1, false)"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "mp": datetime.date(2026, 3, 1),
                        "mc": datetime.date(2026, 4, 30),
                    },
                )
            await s.rollback()

            with pytest.raises(IntegrityError):
                await s.execute(
                    text(
                        "INSERT INTO comparisons (id, name, provider, month_previous, month_current, status, version, is_deleted) "
                        "VALUES (:id, 'Inverted', 'CLARO_FIJO', :mp, :mc, 'BORRADOR', 1, false)"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "mp": datetime.date(2026, 5, 1),
                        "mc": datetime.date(2026, 4, 1),
                    },
                )
            await s.rollback()

            # Valid row passes cleanly
            await s.execute(
                text(
                    "INSERT INTO comparisons (id, name, provider, month_previous, month_current, status, version, is_deleted) "
                    "VALUES (:id, 'Valid Period', 'CLARO_FIJO', :mp, :mc, 'BORRADOR', 1, false)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "mp": datetime.date(2026, 3, 1),
                    "mc": datetime.date(2026, 4, 1),
                },
            )
            await s.commit()

        # 3. Verify downgrade -> c94e82f10b3a and re-upgrade -> head cleanly
        await asyncio.to_thread(command.downgrade, cfg, "c94e82f10b3a")
        async with async_session() as s:
            ver_down = (await s.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
            assert ver_down == "c94e82f10b3a"

        await asyncio.to_thread(command.upgrade, cfg, "head")
        async with async_session() as s:
            ver_up = (await s.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
            assert ver_up == "d4f1a2b3c901"
    finally:
        await engine.dispose()
        drop_conn = await asyncpg.connect(admin_url)
        try:
            await drop_conn.execute(
                f"""
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = '{DISPOSABLE_DB_NAME}' AND pid <> pg_backend_pid()
                """
            )
            await drop_conn.execute(f"DROP DATABASE IF EXISTS {DISPOSABLE_DB_NAME}")
        finally:
            await drop_conn.close()
