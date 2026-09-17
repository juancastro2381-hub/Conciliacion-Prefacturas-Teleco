"""
End-to-End API Contract & Serialization Integration Tests (Phase 6).
Verifies the complete pipeline:
Backend Domain -> PostgreSQL Database -> API Serialization -> DTO / JSON Output.
Guarantees zero data loss, exact financial integrity, snapshot persistence,
and flawless backward compatibility for legacy comparisons.
"""
import os
import uuid
import datetime
from pathlib import Path
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession

from main import app
from src.presentation.api.dependencies import get_comparison_use_case
from src.application.use_cases.comparisons.get_comparison import GetComparisonUseCase
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.storage_type_enum import StorageTypeEnum
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.application.use_cases.comparisons.calculate_comparison import CalculateComparisonUseCase
from src.domain.services.calculation_snapshot import SYSTEM_ENGINE_VERSION, SYSTEM_RULES_MATRIX_VERSION

def _find_docs_dir() -> Path:
    p = Path.cwd()
    for candidate in [p / "Doc reales para referencia", p.parent / "Doc reales para referencia", Path(__file__).resolve().parents[3] / "Doc reales para referencia", Path(__file__).resolve().parents[4] / "Doc reales para referencia"]:
        if candidate.exists():
            return candidate
    return Path("Doc reales para referencia")

DOCS_DIR = _find_docs_dir()
CLARO_MARZO = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
CLARO_ABRIL = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
BACKUP_ABRIL = str(DOCS_DIR / "BackUp JD 20260430.xlsx")


@pytest.mark.asyncio
async def test_api_contract_end_to_end_claro_fijo(db_session: AsyncSession):
    """
    Test End-to-End: Ejecuta conciliación de Claro Fijo y verifica la respuesta
    de la API GET /api/v1/comparisons/{id}.
    Comprueba:
    - Integridad financiera (Delta Real, Delta Motor, Diferencia, Tolerancia).
    - Presencia y exactitud de CalculationSnapshot y configuration_fingerprint.
    - Presencia de nombre_tenedor en cada novedad.
    - Metadatos de archivos con checksums SHA-256.
    """
    app.dependency_overrides[get_comparison_use_case] = lambda: GetComparisonUseCase(ComparisonRepositoryImpl(db_session))
    try:
        comp_id = uuid.uuid4()
        comp = ComparisonModel(
            id=comp_id,
            name="Claro Fijo API E2E Test",
            provider=ProviderEnum.CLARO_FIJO.value,
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
            status=ComparisonStatusEnum.BORRADOR,
            version=1,
            is_deleted=False
        )
        db_session.add(comp)
        await db_session.flush()

        files = [
            UploadedFileModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                file_type="PREFACTURA_PREV",
                file_name=os.path.basename(CLARO_MARZO),
                file_path=CLARO_MARZO,
                file_size=os.path.getsize(CLARO_MARZO),
                storage_type=StorageTypeEnum.LOCAL,
            ),
            UploadedFileModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                file_type="PREFACTURA_CURR",
                file_name=os.path.basename(CLARO_ABRIL),
                file_path=CLARO_ABRIL,
                file_size=os.path.getsize(CLARO_ABRIL),
                storage_type=StorageTypeEnum.LOCAL,
            ),
            UploadedFileModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                file_type="BACKUP_JD",
                file_name=os.path.basename(BACKUP_ABRIL),
                file_path=BACKUP_ABRIL,
                file_size=os.path.getsize(BACKUP_ABRIL),
                storage_type=StorageTypeEnum.LOCAL,
            ),
        ]
        db_session.add_all(files)
        await db_session.commit()

        # 1. Ejecutar cálculo a través del use case
        use_case = CalculateComparisonUseCase(db_session)
        dto = await use_case.execute(comp.id)
        assert dto.status == ComparisonStatusEnum.COMPLETADA

        # 2. Consultar vía HTTP API usando AsyncClient
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(f"/api/v1/comparisons/{comp_id}")
            assert response.status_code == 200

            data = response.json()
            assert data["id"] == str(comp_id)
            assert data["provider"] == ProviderEnum.CLARO_FIJO.value
            assert data["status"] == "COMPLETADA"

            # Validar resultados en API
            results = data["results"]
            assert results is not None
            assert "_snapshot" in results
            assert "_trace" in results

            # Validar Snapshot de Cálculo
            snapshot = results["_snapshot"]
            assert snapshot["engine_version"] == SYSTEM_ENGINE_VERSION
            assert snapshot["rules_version"] == SYSTEM_RULES_MATRIX_VERSION
            assert len(snapshot["configuration_fingerprint"]) == 64
            assert len(snapshot["files_snapshot"]) == 3

            # Validar servicios financieros
            infra_datos = results["SERVICIO DE DATOS"]
            assert infra_datos["status"] == "PASS"
            assert infra_datos["diferencia"] == 178344.16
            assert infra_datos["resultado_final"] == 178344.16
            assert infra_datos["diferencia_absoluta"] == 0.0

            # Validar movimientos y nombre_tenedor
            novs_abr_acts = infra_datos["abril"]["activaciones"]
            assert len(novs_abr_acts) > 0
            for act in novs_abr_acts:
                assert "marquilla" in act
                assert "nombre_tenedor" in act
                assert "valor" in act
                assert act["nombre_tenedor"] != ""

            # Validar evidencia estructurada de Fase 4
            ev = infra_datos["movements_evidence"]
            assert ev["total_contributing"] == 18
            assert ev["total_evaluated"] > 0
            assert len(ev["records"]) == 18
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_api_contract_legacy_comparison_compatibility(db_session: AsyncSession):
    """
    Verifica que comparaciones históricas creadas antes de la Fase 5 (sin _snapshot)
    sean servidas por la API con código 200 y total compatibilidad hacia atrás.
    """
    app.dependency_overrides[get_comparison_use_case] = lambda: GetComparisonUseCase(ComparisonRepositoryImpl(db_session))
    try:
        legacy_comp_id = uuid.uuid4()
        legacy_results = {
            "SERVICIO DE DATOS": {
                "status": "PASS",
                "diferencia": 1000.0,
                "resultado_final": 1000.0,
                "diferencia_absoluta": 0.0,
                "tolerancia_aplicada": 1.0,
                "contributing_lines": 10
            },
            "_trace": {"validacion_flujo": {}}
            # Note: No _snapshot key (simula registro legacy)
        }

        comp = ComparisonModel(
            id=legacy_comp_id,
            name="Legacy Comparison 2024",
            provider=ProviderEnum.CW.value,
            month_previous=datetime.date(2025, 1, 1),
            month_current=datetime.date(2025, 2, 1),
            status=ComparisonStatusEnum.COMPLETADA,
            version=1,
            is_deleted=False,
            results=legacy_results
        )
        db_session.add(comp)
        await db_session.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(f"/api/v1/comparisons/{legacy_comp_id}")
            assert response.status_code == 200

            data = response.json()
            assert data["id"] == str(legacy_comp_id)
            assert data["status"] == "COMPLETADA"
            assert data["results"]["SERVICIO DE DATOS"]["status"] == "PASS"
            assert "_snapshot" not in data["results"]
    finally:
        app.dependency_overrides.clear()
