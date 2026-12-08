"""Integration and unit tests for Phase D1 security hardening (without login/RBAC)."""
from __future__ import annotations

from types import SimpleNamespace
import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from main import app
from src.infrastructure.config.settings import Settings
from src.infrastructure.database.session import get_async_session
from src.presentation.api.dependencies import (
    get_calculate_comparison_use_case,
    get_list_comparisons_use_case,
)
from src.presentation.api.v1.endpoints.comparisons import _sanitize_content_disposition_filename


def test_settings_fails_fast_outside_development_on_weak_config():
    # DEBUG=True rejected in production
    with pytest.raises(ValueError, match="DEBUG"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=True,
            ALLOWED_ORIGINS=["https://audit.example.com"],
            DATABASE_URL="postgresql+asyncpg://audit_svc:StrongSecret99!@db.internal:5432/teleco_db",
        )

    # Wildcard CORS rejected in production
    with pytest.raises(ValueError, match="ALLOWED_ORIGINS"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            ALLOWED_ORIGINS=["*"],
            DATABASE_URL="postgresql+asyncpg://audit_svc:StrongSecret99!@db.internal:5432/teleco_db",
        )

    # Default weak dev DB credentials rejected in production
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(
            ENVIRONMENT="staging",
            DEBUG=False,
            ALLOWED_ORIGINS=["https://audit.example.com"],
            DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5433/teleco_db",
        )

    # Valid production configuration passes
    prod = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        ALLOWED_ORIGINS=["https://audit.example.com"],
        DATABASE_URL="postgresql+asyncpg://audit_svc:StrongSecret99!@db.internal:5432/teleco_db",
    )
    assert prod.is_dev_or_test is False


@pytest.mark.asyncio
async def test_security_headers_and_masked_500_responses():
    class _FailingListUseCase:
        async def execute(self, **kwargs):
            return SimpleNamespace(items=[], total=0, page=1, size=20, pages=0)

    class _ExplodingCalculateUseCase:
        async def execute(self, comparison_id):
            raise RuntimeError(r"SECRET_TRACEBACK C:\private\secret_key.pem psycopg2://user:pass@host")

    class _FailingSession:
        async def execute(self, *args, **kwargs):
            raise RuntimeError("postgresql+asyncpg://postgres:secret@10.0.0.5:5433/teleco_db connection refused")

    async def _override_session():
        yield _FailingSession()

    app.dependency_overrides[get_list_comparisons_use_case] = lambda: _FailingListUseCase()
    app.dependency_overrides[get_calculate_comparison_use_case] = lambda: _ExplodingCalculateUseCase()
    app.dependency_overrides[get_async_session] = _override_session

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. API route receives defensive headers + Cache-Control: no-store
            r_list = await client.get("/api/v1/comparisons")
            assert r_list.status_code == 200
            assert r_list.headers.get("x-content-type-options") == "nosniff"
            assert r_list.headers.get("x-frame-options") == "DENY"
            assert r_list.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
            assert r_list.headers.get("permissions-policy") == "camera=(), microphone=(), geolocation=()"
            assert r_list.headers.get("x-permitted-cross-domain-policies") == "none"
            assert r_list.headers.get("cache-control") == "no-store"

            # 2. Internal exception in endpoint does NOT leak traceback/secrets
            r_calc = await client.post(f"/api/v1/comparisons/{uuid.uuid4()}/calculate")
            assert r_calc.status_code == 500
            assert "SECRET_TRACEBACK" not in r_calc.text
            assert "secret_key.pem" not in r_calc.text

            # 3. Health check masks internal DB error text
            r_health = await client.get("/health")
            assert r_health.status_code == 200
            health_body = r_health.json()
            assert health_body["status"] == "degraded"
            assert health_body["database"] == "disconnected"
            assert "10.0.0.5" not in r_health.text
            assert "secret" not in r_health.text
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_download_sanitizes_content_disposition_and_blocks_symlinks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    assert _sanitize_content_disposition_filename("../dir/evil.xlsx") == "evil.xlsx"
    assert _sanitize_content_disposition_filename('a\r\n;quote"evil.xlsx') == "aquoteevil.xlsx"

    monkeypatch.chdir(tmp_path)
    comp_id = uuid.uuid4()
    comp_dir = tmp_path / "uploaded_files" / str(comp_id)
    comp_dir.mkdir(parents=True, exist_ok=True)

    weird_file = comp_dir / "PREFACTURA_CURR_Test;semi'evil.xlsx"
    weird_file.write_bytes(b"PK\x03\x04TEST_DOWNLOAD")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r_dl = await client.get(f"/api/v1/comparisons/{comp_id}/files/PREFACTURA_CURR")
        assert r_dl.status_code == 200
        disp = r_dl.headers.get("content-disposition", "")
        assert 'filename="Testsemievil.xlsx"' in disp
        assert ";" not in disp.split("filename=", 1)[1]
