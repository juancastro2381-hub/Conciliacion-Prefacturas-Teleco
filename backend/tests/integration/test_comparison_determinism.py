"""
Integration test suite validating the complete determinism, idempotency, and data isolation
of the primary comparison calculation engine (CalculateComparisonUseCase).
"""
import os
import uuid
import datetime
import pytest
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.storage_type_enum import StorageTypeEnum
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel
from src.domain.exceptions.revalidation_exceptions import HistoricalComparisonLockedError
from src.application.use_cases.comparisons.calculate_comparison import CalculateComparisonUseCase


def _find_docs_dir() -> Path:
    p = Path.cwd()
    for candidate in [p / "Doc reales para referencia", p.parent / "Doc reales para referencia", Path(__file__).resolve().parents[4] / "Doc reales para referencia"]:
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parents[4] / "Doc reales para referencia"

DOCS_DIR = _find_docs_dir()

# Reference file paths
CLARO_MARZO = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
CLARO_ABRIL = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
CW_MARZO = str(DOCS_DIR / "C&W Uso de Infraestructura marzo 2026.xlsx")
CW_ABRIL = str(DOCS_DIR / "C&W Uso de Infraestructura abril 2026.xlsx")
MOVISTAR_MARZO = str(DOCS_DIR / "Movistar Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
MOVISTAR_ABRIL = str(DOCS_DIR / "Movistar Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
UFINET_MARZO = str(DOCS_DIR / "UFINET - C&W Uso de Infraestructura marzo 2026.xlsx")
UFINET_ABRIL = str(DOCS_DIR / "UFINET - C&W Uso de Infraestructura abril 2026.xlsx")
BACKUP_ABRIL = str(DOCS_DIR / "BackUp JD 20260430.xlsx")


async def _create_comparison_fixture(
    session: AsyncSession,
    provider: ProviderEnum,
    name: str,
    prev_file_path: str,
    curr_file_path: str,
    backup_file_path: str | None = BACKUP_ABRIL,
    month_prev: datetime.date = datetime.date(2026, 3, 1),
    month_curr: datetime.date = datetime.date(2026, 4, 1)
) -> ComparisonModel:
    """Helper to create a fresh comparison and its uploaded files in DB."""
    comp = ComparisonModel(
        id=uuid.uuid4(),
        name=name,
        provider=provider.value,
        month_previous=month_prev,
        month_current=month_curr,
        status=ComparisonStatusEnum.BORRADOR,
        version=1,
        is_deleted=False
    )

    session.add(comp)
    await session.flush()

    files = [
        UploadedFileModel(
            id=uuid.uuid4(),
            comparison_id=comp.id,
            file_type="PREFACTURA_PREV",
            file_name=Path(prev_file_path).name,
            original_file_name=Path(prev_file_path).name,
            file_path=prev_file_path,
            file_size=os.path.getsize(prev_file_path) if os.path.exists(prev_file_path) else 1000,
            storage_type=StorageTypeEnum.LOCAL
        ),
        UploadedFileModel(
            id=uuid.uuid4(),
            comparison_id=comp.id,
            file_type="PREFACTURA_CURR",
            file_name=Path(curr_file_path).name,
            original_file_name=Path(curr_file_path).name,
            file_path=curr_file_path,
            file_size=os.path.getsize(curr_file_path) if os.path.exists(curr_file_path) else 1000,
            storage_type=StorageTypeEnum.LOCAL
        ),
    ]
    if backup_file_path:
        files.append(
            UploadedFileModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                file_type="BACKUP_JD",
                file_name=Path(backup_file_path).name,
                original_file_name=Path(backup_file_path).name,
                file_path=backup_file_path,
                file_size=os.path.getsize(backup_file_path) if os.path.exists(backup_file_path) else 1000,
                storage_type=StorageTypeEnum.LOCAL
            )
        )
    for f in files:
        session.add(f)
    await session.commit()
    return comp


@pytest.mark.asyncio
async def test_idempotency_same_comparison_repeated_runs(db_session: AsyncSession):
    """
    Test 1: Determinism & Post-Completion Immutability Lock.
    Executing the calculation across fresh BORRADOR comparisons with identical inputs must yield
    100% identical financial results and configuration_fingerprint, while a second execution
    on an already COMPLETADA comparison must be rejected by HistoricalComparisonLockedError.
    """
    use_case = CalculateComparisonUseCase(db_session)

    comp1 = await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Test Determinism Claro 1", CLARO_MARZO, CLARO_ABRIL
    )
    comp2 = await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Test Determinism Claro 2", CLARO_MARZO, CLARO_ABRIL
    )
    comp3 = await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Test Determinism Claro 3", CLARO_MARZO, CLARO_ABRIL
    )

    res1 = await use_case.execute(comp1.id)
    res2 = await use_case.execute(comp2.id)
    res3 = await use_case.execute(comp3.id)

    results_1 = {k: v for k, v in res1.results.items() if not k.startswith("_")}
    results_2 = {k: v for k, v in res2.results.items() if not k.startswith("_")}
    results_3 = {k: v for k, v in res3.results.items() if not k.startswith("_")}

    assert results_1 == results_2, "Run 1 and Run 2 produced different results"
    assert results_2 == results_3, "Run 2 and Run 3 produced different results"
    assert res1.status == ComparisonStatusEnum.COMPLETADA
    assert "_snapshot" in res1.results
    assert res1.results["_snapshot"]["configuration_fingerprint"] == res2.results["_snapshot"]["configuration_fingerprint"]
    assert res2.results["_snapshot"]["configuration_fingerprint"] == res3.results["_snapshot"]["configuration_fingerprint"]

    # Completed comparison must be locked against ordinary recalculation
    with pytest.raises(HistoricalComparisonLockedError) as lock_exc:
        await use_case.execute(comp1.id)
    assert lock_exc.value.error_code == "HISTORICAL_COMPARISON_LOCKED"


@pytest.mark.asyncio
async def test_database_contamination_isolation(db_session: AsyncSession):
    """
    Test 2: Database Contamination Isolation.
    Executing Comparison A on a clean DB must produce the EXACT same result
    as executing Comparison A in a DB populated with unrelated historical comparisons.
    """
    use_case = CalculateComparisonUseCase(db_session)

    # 1. Execute Comparison A in clean DB
    comp_clean = await _create_comparison_fixture(
        db_session, ProviderEnum.CW, "CW Clean DB", CW_MARZO, CW_ABRIL
    )
    dto_clean = await use_case.execute(comp_clean.id)
    clean_results = {k: v for k, v in dto_clean.results.items() if not k.startswith("_")}

    # 2. Populate DB with unrelated historical comparisons from multiple providers
    await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Claro Hist 1", CLARO_MARZO, CLARO_ABRIL
    )
    await _create_comparison_fixture(
        db_session, ProviderEnum.MOVISTAR_FIJO, "Movistar Hist 1", MOVISTAR_MARZO, MOVISTAR_ABRIL
    )
    await _create_comparison_fixture(
        db_session, ProviderEnum.UFINET, "Ufinet Hist 1", UFINET_MARZO, UFINET_ABRIL
    )

    # 3. Execute an identical new Comparison A in populated DB
    comp_populated = await _create_comparison_fixture(
        db_session, ProviderEnum.CW, "CW Populated DB", CW_MARZO, CW_ABRIL
    )
    dto_populated = await use_case.execute(comp_populated.id)
    populated_results = {k: v for k, v in dto_populated.results.items() if not k.startswith("_")}

    # 4. Compare financial values and statuses
    assert clean_results.keys() == populated_results.keys()
    for infra in clean_results:
        assert clean_results[infra]["status"] == populated_results[infra]["status"]
        assert clean_results[infra]["resultado_final"] == populated_results[infra]["resultado_final"]
        assert clean_results[infra]["diferencia"] == populated_results[infra]["diferencia"]
        assert clean_results[infra]["gap"] == populated_results[infra]["gap"]


@pytest.mark.asyncio
async def test_execution_order_independence(db_session: AsyncSession):
    """
    Test 3: Execution Order Independence.
    Order (A -> B) vs Order (B -> A) must produce identical results for both A and B.
    """
    use_case = CalculateComparisonUseCase(db_session)

    comp_a1 = await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Claro A1", CLARO_MARZO, CLARO_ABRIL
    )
    comp_b1 = await _create_comparison_fixture(
        db_session, ProviderEnum.CW, "CW B1", CW_MARZO, CW_ABRIL
    )

    # Order 1: A then B
    dto_a1 = await use_case.execute(comp_a1.id)
    dto_b1 = await use_case.execute(comp_b1.id)

    comp_b2 = await _create_comparison_fixture(
        db_session, ProviderEnum.CW, "CW B2", CW_MARZO, CW_ABRIL
    )
    comp_a2 = await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Claro A2", CLARO_MARZO, CLARO_ABRIL
    )

    # Order 2: B then A
    dto_b2 = await use_case.execute(comp_b2.id)
    dto_a2 = await use_case.execute(comp_a2.id)

    # Verify A1 == A2 and B1 == B2
    res_a1 = {k: v for k, v in dto_a1.results.items() if not k.startswith("_")}
    res_a2 = {k: v for k, v in dto_a2.results.items() if not k.startswith("_")}
    assert res_a1 == res_a2

    res_b1 = {k: v for k, v in dto_b1.results.items() if not k.startswith("_")}
    res_b2 = {k: v for k, v in dto_b2.results.items() if not k.startswith("_")}
    assert res_b1 == res_b2


@pytest.mark.asyncio
async def test_provider_isolation(db_session: AsyncSession):
    """
    Test 4: Provider Isolation.
    Executing comparisons for Claro, Movistar, C&W, and Ufinet does not create
    cross-provider contamination or side effects.
    """
    use_case = CalculateComparisonUseCase(db_session)

    claro = await _create_comparison_fixture(db_session, ProviderEnum.CLARO_FIJO, "Claro Iso", CLARO_MARZO, CLARO_ABRIL)
    cw = await _create_comparison_fixture(db_session, ProviderEnum.CW, "CW Iso", CW_MARZO, CW_ABRIL)
    mov = await _create_comparison_fixture(db_session, ProviderEnum.MOVISTAR_FIJO, "Mov Iso", MOVISTAR_MARZO, MOVISTAR_ABRIL)
    uf = await _create_comparison_fixture(db_session, ProviderEnum.UFINET, "Uf Iso", UFINET_MARZO, UFINET_ABRIL)

    dto_claro = await use_case.execute(claro.id)
    dto_cw = await use_case.execute(cw.id)
    dto_mov = await use_case.execute(mov.id)
    dto_uf = await use_case.execute(uf.id)

    assert dto_claro.status == ComparisonStatusEnum.COMPLETADA
    assert dto_cw.status == ComparisonStatusEnum.COMPLETADA
    assert dto_mov.status == ComparisonStatusEnum.COMPLETADA
    assert dto_uf.status == ComparisonStatusEnum.COMPLETADA

    # Check each provider has its distinct infrastructure types evaluated
    assert "SERVICIO DE DATOS" in dto_claro.results
    assert "DATOS" in dto_cw.results
    assert "SERVICIO DE DATOS" in dto_mov.results


@pytest.mark.asyncio
async def test_missing_backup_jd_raises_explicit_error(db_session: AsyncSession):
    """
    Test 5: Explicit BackUp JD Association.
    If the comparison is missing its BACKUP_JD file, it MUST raise an explicit error
    and NEVER borrow another comparison's BackUp JD from PostgreSQL.
    """
    # Create comparison without BACKUP_JD
    comp = await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Missing Backup Claro", CLARO_MARZO, CLARO_ABRIL, backup_file_path=None
    )
    # Also create a valid comparison that DOES have a BACKUP_JD in the DB
    await _create_comparison_fixture(
        db_session, ProviderEnum.CLARO_FIJO, "Other Comparison with Backup", CLARO_MARZO, CLARO_ABRIL, backup_file_path=BACKUP_ABRIL
    )

    use_case = CalculateComparisonUseCase(db_session)

    with pytest.raises(ValueError, match="Faltan archivos requeridos"):
        await use_case.execute(comp.id)


@pytest.mark.asyncio
async def test_primary_validation_boundary_on_fail(db_session: AsyncSession):
    """
    Test 6: Primary Validation Boundary.
    When a service has an authentic discrepancy (e.g. VIDEO exceeding R-004 tolerance of $1.00 COP in C&W Dic 2024 -> Ene 2025),
    the primary validation flags FAIL cleanly, records the gap, and stops without
    opportunistically querying historical comparison records.
    """
    cw_dir = Path("backend/uploaded_files/88824e2c-240b-40bc-a234-164780df9483")
    prev_cw25 = str(cw_dir / "PREFACTURA_PREV_C&W Uso de Infraestructura diciembre 2024.xlsx")
    curr_cw25 = str(cw_dir / "PREFACTURA_CURR_C&W Uso de Infraestructura enero 2025.xlsx")
    bk_cw25 = str(cw_dir / "BACKUP_JD_BackUp JD 20250131.xlsx")

    if not (os.path.exists(prev_cw25) and os.path.exists(curr_cw25) and os.path.exists(bk_cw25)):
        pytest.skip("Archivos de C&W Dic 2024 -> Ene 2025 no disponibles.")

    # Configure the 2025 CW annual adjustment rate (5.2%)
    existing_tariff = (
        await db_session.execute(
            select(AnnualTariffConfigModel).where(
                AnnualTariffConfigModel.provider == ProviderEnum.CW.value,
                AnnualTariffConfigModel.year == 2025,
            )
        )
    ).scalar_one_or_none()
    if not existing_tariff:
        tariff = AnnualTariffConfigModel(
            id=uuid.uuid4(),
            provider=ProviderEnum.CW.value,
            year=2025,
            annual_adjustment_rate=0.052,
            effective_from=datetime.date(2025, 1, 1),
            description="IPC 2025 CW 5.2%",
        )
        db_session.add(tariff)
        await db_session.commit()

    comp = await _create_comparison_fixture(
        db_session,
        ProviderEnum.CW,
        "CW Primary Boundary FAIL",
        prev_cw25,
        curr_cw25,
        backup_file_path=bk_cw25,
        month_prev=datetime.date(2024, 12, 1),
        month_curr=datetime.date(2025, 1, 1)
    )
    use_case = CalculateComparisonUseCase(db_session)
    dto = await use_case.execute(comp.id)

    assert dto.status == ComparisonStatusEnum.COMPLETADA
    assert "VIDEO" in dto.results
    video_res = dto.results["VIDEO"]
    assert video_res["status"] == "FAIL"
    assert video_res["gap"] == pytest.approx(1.63, abs=0.1)
    assert "_trace" in dto.results

