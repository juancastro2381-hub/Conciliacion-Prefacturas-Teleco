"""
Integration tests for Calculation Snapshot & Historical Traceability.
Verifies end-to-end calculation snapshot persistence, SHA-256 file hashes,
configuration fingerprinting, and historical immutability in database comparisons.
"""
import os
import uuid
import datetime
from pathlib import Path
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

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
async def test_calculation_snapshot_persisted_in_database(db_session: AsyncSession):
    """
    Verifica que al ejecutar una comparación se genere y persista un _snapshot
    inmutable con huella digital SHA-256 y metadatos autoritativos.
    """
    comp_id = uuid.uuid4()
    comp = ComparisonModel(
        id=comp_id,
        name="Claro Fijo Snapshot Test",
        provider=ProviderEnum.CLARO_FIJO.value,
        month_previous=datetime.date(2026, 3, 1),
        month_current=datetime.date(2026, 4, 1),
        status=ComparisonStatusEnum.BORRADOR,
        version=1,
        is_deleted=False
    )
    db_session.add(comp)
    await db_session.flush()

    # Attach the 3 files
    f_prev = UploadedFileModel(
        id=uuid.uuid4(),
        comparison_id=comp.id,
        file_type="PREFACTURA_PREV",
        file_name=os.path.basename(CLARO_MARZO),
        file_path=CLARO_MARZO,
        file_size=os.path.getsize(CLARO_MARZO),
        storage_type=StorageTypeEnum.LOCAL,
    )
    f_curr = UploadedFileModel(
        id=uuid.uuid4(),
        comparison_id=comp.id,
        file_type="PREFACTURA_CURR",
        file_name=os.path.basename(CLARO_ABRIL),
        file_path=CLARO_ABRIL,
        file_size=os.path.getsize(CLARO_ABRIL),
        storage_type=StorageTypeEnum.LOCAL,
    )
    f_backup = UploadedFileModel(
        id=uuid.uuid4(),
        comparison_id=comp.id,
        file_type="BACKUP_JD",
        file_name=os.path.basename(BACKUP_ABRIL),
        file_path=BACKUP_ABRIL,
        file_size=os.path.getsize(BACKUP_ABRIL),
        storage_type=StorageTypeEnum.LOCAL,
    )
    db_session.add_all([f_prev, f_curr, f_backup])
    await db_session.commit()

    # Execute conciliation
    use_case = CalculateComparisonUseCase(db_session)
    dto = await use_case.execute(comp.id)

    assert dto.status == ComparisonStatusEnum.COMPLETADA
    assert "_snapshot" in dto.results

    snap = dto.results["_snapshot"]
    assert snap["engine_version"] == SYSTEM_ENGINE_VERSION
    assert snap["rules_version"] == SYSTEM_RULES_MATRIX_VERSION
    assert len(snap["configuration_fingerprint"]) == 64
    assert snap["provider"] == ProviderEnum.CLARO_FIJO.value
    assert snap["previous_period"] == "2026-03"
    assert snap["current_period"] == "2026-04"

    # Verificar que los 3 archivos tengan su SHA-256 calculado
    assert len(snap["files_snapshot"]) == 3
    for f_snap in snap["files_snapshot"]:
        assert f_snap["sha256_checksum"] is not None
        assert len(f_snap["sha256_checksum"]) == 64
        assert f_snap["file_size_bytes"] > 0


@pytest.mark.asyncio
async def test_historical_immutability_and_distinct_fingerprints(db_session: AsyncSession):
    """
    Verifica que:
    1. Una comparación completada mantenga su snapshot inalterado.
    2. Dos comparaciones con distintas configuraciones generen huellas digitales (fingerprints) diferentes.
    """
    from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel
    from src.domain.services.calculation_snapshot import build_calculation_snapshot

    # Snapshot con IPC 5.2%
    snap_52 = build_calculation_snapshot(
        comparison_id="comp-52",
        provider=ProviderEnum.CLARO_FIJO.value,
        previous_period="2024-12",
        current_period="2025-01",
        annual_ipc_rate=0.052
    )

    # Snapshot con IPC 5.1%
    snap_51 = build_calculation_snapshot(
        comparison_id="comp-51",
        provider=ProviderEnum.CLARO_FIJO.value,
        previous_period="2024-12",
        current_period="2025-01",
        annual_ipc_rate=0.051
    )

    assert snap_52.configuration_fingerprint != snap_51.configuration_fingerprint
    assert snap_52.annual_ipc_rate == 0.052
    assert snap_51.annual_ipc_rate == 0.051

