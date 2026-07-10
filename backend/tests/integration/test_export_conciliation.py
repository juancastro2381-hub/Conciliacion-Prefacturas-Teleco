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

    await engine.dispose()
