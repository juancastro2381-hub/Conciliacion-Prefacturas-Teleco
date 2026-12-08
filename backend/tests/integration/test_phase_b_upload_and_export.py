"""Integration tests for Phase B: upload validation, MIME persistence, inventory guard & export sanitization."""
from __future__ import annotations

import datetime
import io
import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from main import app
from src.application.use_cases.comparisons.export_conciliation import ExportConciliationUseCase
from src.application.use_cases.comparisons.upload_comparison_file import UploadComparisonFileUseCase
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.infrastructure.config.settings import settings
from src.infrastructure.database.base import Base
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.presentation.api.dependencies import (
    get_bulk_import_inventory_use_case,
    get_upload_comparison_file_use_case,
)

DOCS_DIR = Path(__file__).resolve().parents[3] / "Doc reales para referencia"


async def _make_sqlite_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    return engine, session_factory


@pytest.mark.asyncio
async def test_upload_endpoint_validates_size_provider_period_duplicate_and_mime_type(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    claro_marzo = DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx"
    claro_abril = DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx"
    cw_abril = DOCS_DIR / "C&W Uso de Infraestructura abril 2026.xlsx"
    if not (claro_marzo.exists() and claro_abril.exists() and cw_abril.exists()):
        pytest.skip("Reference workbooks not found")

    engine, session_factory = await _make_sqlite_session()
    try:
        async with session_factory() as session:
            comp_id = uuid.uuid4()
            session.add(
                ComparisonModel(
                    id=comp_id,
                    name="Phase B Upload Test Claro",
                    provider=ProviderEnum.CLARO_FIJO.value,
                    month_previous=datetime.date(2026, 3, 1),
                    month_current=datetime.date(2026, 4, 1),
                    status=ComparisonStatusEnum.BORRADOR.value,
                    version=1,
                    is_deleted=False,
                )
            )
            await session.commit()

            app.dependency_overrides[get_upload_comparison_file_use_case] = lambda: UploadComparisonFileUseCase(session)
            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    # 1. Valid PREFACTURA_PREV upload persists mime_type
                    r_ok = await client.post(
                        f"/api/v1/comparisons/{comp_id}/files?file_type=PREFACTURA_PREV",
                        files={
                            "file": (
                                "../unsafe/path/Claro_Marzo.xlsx",
                                claro_marzo.read_bytes(),
                                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            )
                        },
                    )
                    assert r_ok.status_code == 201
                    body = r_ok.json()
                    assert body["file_name"] == "Claro_Marzo.xlsx"
                    assert body["mime_type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

                    # 2. Duplicate SHA-256 across different slot (same March file uploaded to PREFACTURA_CURR) -> 422
                    r_dup = await client.post(
                        f"/api/v1/comparisons/{comp_id}/files?file_type=PREFACTURA_CURR",
                        files={
                            "file": (
                                "Copia_Marzo.xlsx",
                                claro_marzo.read_bytes(),
                                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            )
                        },
                    )
                    assert r_dup.status_code == 422
                    assert r_dup.json()["detail"]["error_code"] == "DUPLICATE_FILE_CONTENT"

                    # 3. Wrong provider -> 422 PROVIDER_MISMATCH
                    r_prov = await client.post(
                        f"/api/v1/comparisons/{comp_id}/files?file_type=PREFACTURA_CURR",
                        files={
                            "file": (
                                "CW_Abril.xlsx",
                                cw_abril.read_bytes(),
                                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            )
                        },
                    )
                    assert r_prov.status_code == 422
                    assert r_prov.json()["detail"]["error_code"] == "PROVIDER_MISMATCH"

                    # 4. Oversized upload -> 413 FILE_TOO_LARGE
                    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 0)
                    r_big = await client.post(
                        f"/api/v1/comparisons/{comp_id}/files?file_type=PREFACTURA_CURR",
                        files={
                            "file": (
                                "Claro_Abril.xlsx",
                                claro_abril.read_bytes(),
                                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            )
                        },
                    )
                    assert r_big.status_code == 413
                    assert r_big.json()["detail"]["error_code"] == "FILE_TOO_LARGE"
            finally:
                app.dependency_overrides.clear()

            row = (
                await session.execute(
                    select(UploadedFileModel).where(UploadedFileModel.comparison_id == comp_id)
                )
            ).scalar_one()
            assert row.mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_inventory_import_rejects_invalid_zip_and_bad_filenames(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)

    class _DummyBulkUseCase:
        async def execute(self, **kwargs):
            raise AssertionError("Use case should not run for invalid XLSX containers")

    app.dependency_overrides[get_bulk_import_inventory_use_case] = lambda: _DummyBulkUseCase()
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            r_bad_ext = await client.post(
                "/api/v1/inventory/import",
                files={"file": ("evil.txt", b"hello", "text/plain")},
            )
            assert r_bad_ext.status_code == 400

            r_bad_zip = await client.post(
                "/api/v1/inventory/import",
                files={
                    "file": (
                        "../../fakexlsx.xlsx",
                        b"NOT_A_ZIP_CONTAINER",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
            )
            assert r_bad_zip.status_code == 422
            assert r_bad_zip.json()["detail"]["error_code"] == "INVALID_XLSX_MAGIC"

            wb = Workbook()
            buf = io.BytesIO()
            wb.save(buf)
            monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 0)
            r_big = await client.post(
                "/api/v1/inventory/import",
                files={
                    "file": (
                        "inventory.xlsx",
                        buf.getvalue(),
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
            )
            assert r_big.status_code == 413
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_export_excludes_internal_keys_and_neutralizes_formula_injection():
    engine, session_factory = await _make_sqlite_session()
    try:
        async with session_factory() as session:
            comp_id = uuid.uuid4()
            comp = ComparisonModel(
                id=comp_id,
                name="=CMD('calc') Marzo-Abril",
                provider=ProviderEnum.CW.value,
                month_previous=datetime.date(2026, 3, 1),
                month_current=datetime.date(2026, 4, 1),
                status=ComparisonStatusEnum.COMPLETADA.value,
                version=1,
                is_deleted=False,
                results={
                    "=HYPERLINK(\"http://evil\",\"DATOS\")": {
                        "contraprestacion": 150000.0,
                        "diferencia": 25000.0,
                        "resultado_final": 25000.0,
                        "status": "PASS",
                        "marzo": {"activaciones": [], "cancelaciones": []},
                        "abril": {
                            "activaciones": [{"dia": 1, "dias": 10, "valor": 25000.0, "marquilla": "M1"}],
                            "cancelaciones": [],
                        },
                    },
                    "_snapshot": {"engine_version": "1.2.0", "diferencia": 999999.0},
                    "_trace": {"events": ["internal"]},
                },
            )
            session.add(comp)
            await session.commit()

            uc = ExportConciliationUseCase(session)
            stream, _ = await uc.execute(comp_id)
            wb = load_workbook(stream, data_only=False)
            ws = wb.active

            # Title cannot start with a formula trigger and injected service name must be apostrophe-escaped
            assert not str(ws["B2"].value).startswith(("=", "+", "-", "@"))
            assert ws["B5"].value == "'=HYPERLINK(\"http://evil\",\"DATOS\")"
            # _snapshot & _trace must not appear as rows in Contraprestaciones
            col_b_vals = [ws.cell(row=r, column=2).value for r in range(5, 10)]
            assert "_snapshot" not in col_b_vals
            assert "_trace" not in col_b_vals
            # Intentional Excel formulas & numeric values preserved
            assert ws["E5"].value == "=C5/30"
            assert ws["G5"].value == "=E5*0.55"
            assert ws["C5"].value == 150000.0
            delta_real_cells = [
                ws.cell(row=r, column=3).value
                for r in range(1, ws.max_row + 1)
                if ws.cell(row=r, column=2).value == "Diferencia Prefactura (Delta Real)"
            ]
            assert delta_real_cells == [25000.0]
    finally:
        await engine.dispose()
