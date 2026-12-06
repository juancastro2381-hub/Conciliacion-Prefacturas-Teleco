"""
Integration test for ExportConciliationUseCase.
"""
import pytest
import uuid
from datetime import date
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from openpyxl import load_workbook

from src.infrastructure.database.base import Base
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.application.use_cases.comparisons.export_conciliation import ExportConciliationUseCase


@pytest.mark.asyncio
async def test_export_conciliation():
    # 1. Initialize SQLite engine
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with AsyncSessionLocal() as session:
        # 2. Insert dummy comparison with results
        comp_id = uuid.uuid4()
        comp = ComparisonModel(
            id=comp_id,
            name="Test Export Comparison",
            provider="CLARO_FIJO",
            month_previous=date(2026, 3, 1),
            month_current=date(2026, 4, 30),
            status="COMPLETADA",
            version=1,
            is_deleted=False,
            results={
                "SERVICIO DE DATOS": {
                    "contraprestacion": 129704.842,
                    "r55": 2377.922,
                    "diferencia": 178344.16,
                    "resultado_final": 178344.16,
                    "status": "PASS",
                    "marzo": {
                        "activaciones": [{"dia": 14, "valor": 38594.87, "marquilla": "MOCK_1"}],
                        "cancelaciones": []
                    },
                    "abril": {
                        "activaciones": [],
                        "cancelaciones": []
                    }
                }
            }
        )
        session.add(comp)
        await session.commit()

        # 3. Run exporter
        uc = ExportConciliationUseCase(session)
        file_stream, filename = await uc.execute(comp_id)

        # 4. Verify workbook
        assert filename.startswith("Resultado_Conciliacion_CLARO_FIJO_")
        assert filename.endswith(".xlsx")
        assert file_stream is not None

        wb = load_workbook(file_stream)
        assert "CLARO_FIJO" in wb.sheetnames
        ws = wb["CLARO_FIJO"]
        
        # Verify title or header
        assert ws["B2"].value == "REPORTE OFICIAL DE CONCILIACIÓN — Test Export Comparison"
        assert ws["B4"].value == "Tipo de Infraestructura"
        assert ws["B5"].value == "SERVICIO DE DATOS"
        assert ws["C5"].value == 129704.842

        prev_headers = [(c.row, c.value) for c in ws["B"] if isinstance(c.value, str) and c.value.startswith("Mes Anterior")]
        curr_headers = [(c.row, c.value) for c in ws["K"] if isinstance(c.value, str) and c.value.startswith("Mes Actual")]
        assert prev_headers == [(prev_headers[0][0], "Mes Anterior (Marzo)")]
        assert curr_headers == [(prev_headers[0][0], "Mes Actual (Abril)")]

    await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "month_previous,month_current,expected_prev,expected_curr",
    [
        (date(2026, 7, 1), date(2026, 8, 31), "Mes Anterior (Julio)", "Mes Actual (Agosto)"),
        (date(2025, 12, 1), date(2026, 1, 31), "Mes Anterior (Diciembre)", "Mes Actual (Enero)"),
        (date(2024, 1, 1), date(2024, 2, 29), "Mes Anterior (Enero)", "Mes Actual (Febrero)"),
        (date(2026, 2, 1), date(2026, 3, 31), "Mes Anterior (Febrero)", "Mes Actual (Marzo)"),
    ],
)
async def test_export_conciliation_dynamic_month_headers(
    month_previous: date,
    month_current: date,
    expected_prev: str,
    expected_curr: str,
):
    """Regresión: los encabezados de novedades reflejan el período real (sin Marzo/Abril fijos)."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with AsyncSessionLocal() as session:
        comp_id = uuid.uuid4()
        comp = ComparisonModel(
            id=comp_id,
            name="Dynamic Month Header Test",
            provider="CW",
            month_previous=month_previous,
            month_current=month_current,
            status="COMPLETADA",
            version=1,
            is_deleted=False,
            results={
                "MIXTO": {
                    "contraprestacion": 150369.61,
                    "r55": 82703.285,
                    "diferencia": 41351.64,
                    "resultado_final": 41351.65,
                    "status": "PASS",
                    "marzo": {"activaciones": [], "cancelaciones": []},
                    "abril": {
                        "activaciones": [{"dia": 1, "valor": 82703.285, "marquilla": "21A04C38"}],
                        "cancelaciones": [],
                    },
                }
            },
        )
        session.add(comp)
        await session.commit()

        uc = ExportConciliationUseCase(session)
        file_stream, _ = await uc.execute(comp_id)
        wb = load_workbook(file_stream)
        ws = wb.active

        prev_headers = [(c.row, c.value) for c in ws["B"] if isinstance(c.value, str) and c.value.startswith("Mes Anterior")]
        curr_headers = [(c.row, c.value) for c in ws["K"] if isinstance(c.value, str) and c.value.startswith("Mes Actual")]

        assert len(prev_headers) == 1
        assert len(curr_headers) == 1
        assert prev_headers[0][0] == curr_headers[0][0]
        assert prev_headers[0][1] == expected_prev
        assert curr_headers[0][1] == expected_curr

    await engine.dispose()
