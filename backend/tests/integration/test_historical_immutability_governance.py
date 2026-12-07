"""
Integration & Governance Tests — Historical Comparison Immutability & Revalidation Governance.
All tests run exclusively against isolated in-memory SQLite sessions (`db_session`) and FastAPI ASGI transport;
zero operations touch operational PostgreSQL (`teleco_db`).
"""
import copy
import datetime
import os
import uuid
from pathlib import Path
from typing import Any, Optional

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from main import app
from src.application.use_cases.comparisons import calculate_comparison as calc_mod
from src.application.use_cases.comparisons.calculate_comparison import (
    CalculateComparisonUseCase,
    capture_original_comparison_state,
    extract_persisted_financial_status,
)
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.storage_type_enum import StorageTypeEnum
from src.domain.exceptions.revalidation_exceptions import (
    HistoricalComparisonLockedError,
    ImmutableRevalidationRecordError,
)
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.repositories.comparison_revalidation_repository_impl import (
    ComparisonRevalidationRepositoryImpl,
)
from src.presentation.api.dependencies import get_calculate_comparison_use_case


def _find_docs_dir() -> Path:
    p = Path.cwd()
    for candidate in [
        p / "Doc reales para referencia",
        p.parent / "Doc reales para referencia",
        Path(__file__).resolve().parents[3] / "Doc reales para referencia",
        Path(__file__).resolve().parents[4] / "Doc reales para referencia",
    ]:
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parents[4] / "Doc reales para referencia"


DOCS_DIR = _find_docs_dir()
PROVIDER_FILES = {
    ProviderEnum.CLARO_FIJO: (
        str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx"),
        str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx"),
    ),
    ProviderEnum.CW: (
        str(DOCS_DIR / "C&W Uso de Infraestructura marzo 2026.xlsx"),
        str(DOCS_DIR / "C&W Uso de Infraestructura abril 2026.xlsx"),
    ),
    ProviderEnum.MOVISTAR_FIJO: (
        str(DOCS_DIR / "Movistar Fijo - C&W Uso de Infraestructura marzo 2026.xlsx"),
        str(DOCS_DIR / "Movistar Fijo - C&W Uso de Infraestructura abril 2026.xlsx"),
    ),
    ProviderEnum.UFINET: (
        str(DOCS_DIR / "UFINET - C&W Uso de Infraestructura marzo 2026.xlsx"),
        str(DOCS_DIR / "UFINET - C&W Uso de Infraestructura abril 2026.xlsx"),
    ),
}
BACKUP_ABRIL = str(DOCS_DIR / "BackUp JD 20260430.xlsx")


async def _create_comparison(
    session: AsyncSession,
    provider: ProviderEnum = ProviderEnum.CLARO_FIJO,
    status: str = ComparisonStatusEnum.BORRADOR.value,
    results: Optional[dict[str, Any]] = None,
    attach_files: bool = True,
    attach_backup: bool = True,
    completed_at: Optional[datetime.datetime] = None,
) -> ComparisonModel:
    prev_path, curr_path = PROVIDER_FILES[provider]
    comp = ComparisonModel(
        id=uuid.uuid4(),
        name=f"Governance Test {provider.value} ({status})",
        provider=provider.value,
        month_previous=datetime.date(2026, 3, 1),
        month_current=datetime.date(2026, 4, 1),
        status=status,
        results=copy.deepcopy(results) if results is not None else None,
        completed_at=completed_at,
        version=1,
        is_deleted=False,
    )
    session.add(comp)
    await session.flush()

    if attach_files:
        files = [
            UploadedFileModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                file_type="PREFACTURA_PREV",
                file_name=Path(prev_path).name,
                original_file_name=Path(prev_path).name,
                file_path=prev_path,
                file_size=os.path.getsize(prev_path) if os.path.exists(prev_path) else 1000,
                storage_type=StorageTypeEnum.LOCAL,
            ),
            UploadedFileModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                file_type="PREFACTURA_CURR",
                file_name=Path(curr_path).name,
                original_file_name=Path(curr_path).name,
                file_path=curr_path,
                file_size=os.path.getsize(curr_path) if os.path.exists(curr_path) else 1000,
                storage_type=StorageTypeEnum.LOCAL,
            ),
        ]
        if attach_backup:
            files.append(
                UploadedFileModel(
                    id=uuid.uuid4(),
                    comparison_id=comp.id,
                    file_type="BACKUP_JD",
                    file_name=Path(BACKUP_ABRIL).name,
                    original_file_name=Path(BACKUP_ABRIL).name,
                    file_path=BACKUP_ABRIL,
                    file_size=os.path.getsize(BACKUP_ABRIL) if os.path.exists(BACKUP_ABRIL) else 1000,
                    storage_type=StorageTypeEnum.LOCAL,
                )
            )
        session.add_all(files)

    await session.commit()
    return comp


def _sample_results(status: str, amount: float = 1000.0, engine_version: str = "1.0.0", fp: str = "a" * 64) -> dict[str, Any]:
    return {
        "SERVICIO DE DATOS": {
            "status": status,
            "resultado_final": amount,
            "delta_motor": amount,
            "diferencia": amount if status == "PASS" else 0.0,
            "diferencia_absoluta": 0.0 if status == "PASS" else abs(amount),
            "tolerancia_aplicada": 1.0,
            "marzo": {"activaciones": [], "cancelaciones": []},
            "abril": {"activaciones": [], "cancelaciones": []},
            "movements_evidence": {"total_evaluated": 0, "total_contributing": 0, "records": []},
        },
        "_snapshot": {
            "engine_version": engine_version,
            "rules_version": "1.0.0",
            "configuration_fingerprint": fp,
            "calculation_timestamp": "2026-11-30T08:00:00+00:00",
        },
    }


# ---------------------------------------------------------------------------
# A. Completed Comparison Protection (Cases 1–8)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider",
    [ProviderEnum.CLARO_FIJO, ProviderEnum.CW, ProviderEnum.MOVISTAR_FIJO, ProviderEnum.UFINET],
)
async def test_completed_comparison_rejected_across_all_providers_and_api(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    provider: ProviderEnum,
):
    """
    Cases 1-8:
    - Any COMPLETADA comparison across all providers is rejected before engine execution.
    - results, status, _snapshot, comparison_revalidations, and comparison_logs remain untouched.
    - HTTP POST /calculate returns 409 Conflict (HISTORICAL_COMPARISON_LOCKED) even if force=true is sent.
    """
    original_results = _sample_results("FAIL", amount=432692.63, engine_version="1.0.0", fp="b" * 64)
    comp = await _create_comparison(
        db_session,
        provider=provider,
        status=ComparisonStatusEnum.COMPLETADA.value,
        results=original_results,
        completed_at=datetime.datetime(2026, 11, 30, 8, 58, 51, tzinfo=datetime.timezone.utc),
    )

    # Seed existing baseline revalidation #1
    rev1 = ComparisonRevalidationModel(
        id=uuid.uuid4(),
        comparison_id=comp.id,
        revalidation_number=1,
        revalidated_at=datetime.datetime(2026, 11, 30, 8, 58, 51, tzinfo=datetime.timezone.utc),
        engine_version="1.0.0",
        engine_build_id="AUTHORITATIVE_HEAD",
        rules_version="1.0.0",
        parser_version="1.0.0",
        commercial_calendar_version="1.0.0",
        movement_contract_version="1.0.0",
        tolerance_model_version="1.2.0",
        tolerance_base_cop=1.00,
        annual_ipc_rate=0.0,
        configuration_fingerprint="b" * 64,
        input_files_digest="c" * 64,
        files_snapshot=[{"file_type": "BACKUP_JD", "sha256_checksum": "d" * 64}],
        original_lifecycle_status="COMPLETADA",
        recalculated_lifecycle_status="COMPLETADA",
        original_financial_status="FAIL",
        recalculated_financial_status="FAIL",
        has_financial_status_change=False,
        has_financial_difference=False,
        recalculated_results=copy.deepcopy(original_results),
        differences_versus_original={},
        primary_root_cause="NO_DIFFERENCE",
        secondary_root_causes=[],
        revalidation_reason="Historical baseline #1",
        provenance="CALCULATE_COMPARISON_PIPELINE",
    )
    db_session.add(rev1)
    await db_session.commit()

    engine_calls = 0

    def _spy_engine(*args, **kwargs):
        nonlocal engine_calls
        engine_calls += 1
        raise AssertionError("Calculation engine must NOT execute for COMPLETADA comparisons")

    monkeypatch.setattr(calc_mod, "calculate_conciliation_for_provider", _spy_engine)
    comp_id = comp.id

    # Direct use-case call rejected
    use_case = CalculateComparisonUseCase(db_session)
    with pytest.raises(HistoricalComparisonLockedError) as exc_info:
        await use_case.execute(comp_id)
    assert exc_info.value.error_code == "HISTORICAL_COMPARISON_LOCKED"
    assert exc_info.value.comparison_id == str(comp_id)
    assert exc_info.value.current_status == "COMPLETADA"
    assert engine_calls == 0

    # Backend HTTP endpoint enforces lock (409 Conflict) and rejects bypass flags
    app.dependency_overrides[get_calculate_comparison_use_case] = lambda: CalculateComparisonUseCase(db_session)
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                f"/api/v1/comparisons/{comp_id}/calculate?force=true&allow_recalculation=true",
                json={"force": True, "allow_recalculation": True},
            )
            assert resp.status_code == 409
            body = resp.json()
            assert body["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"
            assert body["detail"]["comparison_id"] == str(comp_id)
            assert body["detail"]["status"] == "COMPLETADA"
    finally:
        app.dependency_overrides.clear()

    assert engine_calls == 0

    # Verify DB state completely unchanged
    persisted = (
        await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp_id))
    ).scalar_one()
    assert persisted.status == ComparisonStatusEnum.COMPLETADA.value
    assert persisted.results == original_results
    assert persisted.results["_snapshot"] == original_results["_snapshot"]

    reval_count = (
        await db_session.execute(
            select(func.count(ComparisonRevalidationModel.id)).where(
                ComparisonRevalidationModel.comparison_id == comp_id
            )
        )
    ).scalar_one()
    assert reval_count == 1

    log_count = (
        await db_session.execute(
            select(func.count(ComparisonLogModel.id)).where(ComparisonLogModel.comparison_id == comp_id)
        )
    ).scalar_one()
    assert log_count == 0


# ---------------------------------------------------------------------------
# B. Eligible Comparisons & Error/Rollback Behavior (Cases 9–11)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_eligible_borrador_executes_then_locks_and_missing_files_rejected(db_session: AsyncSession):
    """
    Cases 9 & 10:
    - Eligible BORRADOR comparison executes via HTTP API -> 200 OK -> transitions to COMPLETADA.
    - Initial Revalidation #1 records original_lifecycle_status='BORRADOR' and original_financial_status='NOT_CALCULATED'.
    - Subsequent call on the same comparison is locked -> 409 Conflict.
    - Missing required files raises ValueError / HTTP 400 with zero DB mutations.
    """
    comp = await _create_comparison(
        db_session,
        provider=ProviderEnum.CLARO_FIJO,
        status=ComparisonStatusEnum.BORRADOR.value,
        results=None,
    )
    missing_backup_comp = await _create_comparison(
        db_session,
        provider=ProviderEnum.CLARO_FIJO,
        status=ComparisonStatusEnum.BORRADOR.value,
        attach_backup=False,
    )
    comp_id = comp.id
    missing_id = missing_backup_comp.id

    app.dependency_overrides[get_calculate_comparison_use_case] = lambda: CalculateComparisonUseCase(db_session)
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # First run on eligible BORRADOR succeeds
            resp_ok = await client.post(f"/api/v1/comparisons/{comp_id}/calculate")
            assert resp_ok.status_code == 200
            data = resp_ok.json()
            assert data["status"] == "COMPLETADA"
            assert "_snapshot" in data["results"]

            # Second run on now-COMPLETADA comparison returns 409 Conflict
            resp_locked = await client.post(f"/api/v1/comparisons/{comp_id}/calculate")
            assert resp_locked.status_code == 409
            assert resp_locked.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"

            # Missing files preserves validation error (400 Bad Request)
            resp_missing = await client.post(f"/api/v1/comparisons/{missing_id}/calculate")
            assert resp_missing.status_code == 400
    finally:
        app.dependency_overrides.clear()

    reval = (
        await db_session.execute(
            select(ComparisonRevalidationModel).where(ComparisonRevalidationModel.comparison_id == comp_id)
        )
    ).scalar_one()
    assert reval.revalidation_number == 1
    assert reval.original_lifecycle_status == "BORRADOR"
    assert reval.recalculated_lifecycle_status == "COMPLETADA"
    assert reval.original_financial_status == "NOT_CALCULATED"
    assert reval.has_financial_status_change is False


@pytest.mark.asyncio
async def test_failed_calculation_rolls_back_all_writes(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Case 11: Failure inside calculation engine rolls back the entire transaction
    and leaves persisted status, results, revalidations, and logs unchanged.
    """
    prior_results = _sample_results("FAIL", amount=500.0)
    comp = await _create_comparison(
        db_session,
        provider=ProviderEnum.CLARO_FIJO,
        status=ComparisonStatusEnum.ERROR.value,
        results=prior_results,
    )
    comp_id = comp.id

    def _boom(*args, **kwargs):
        raise RuntimeError("Simulated engine failure")

    monkeypatch.setattr(calc_mod, "calculate_conciliation_for_provider", _boom)

    use_case = CalculateComparisonUseCase(db_session)
    with pytest.raises(RuntimeError, match="Simulated engine failure"):
        await use_case.execute(comp_id)

    db_session.expire_all()
    persisted = (
        await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp_id))
    ).scalar_one()
    assert persisted.status == ComparisonStatusEnum.ERROR.value
    assert persisted.results == prior_results

    reval_count = (
        await db_session.execute(
            select(func.count(ComparisonRevalidationModel.id)).where(
                ComparisonRevalidationModel.comparison_id == comp_id
            )
        )
    ).scalar_one()
    log_count = (
        await db_session.execute(
            select(func.count(ComparisonLogModel.id)).where(ComparisonLogModel.comparison_id == comp_id)
        )
    ).scalar_one()
    assert reval_count == 0
    assert log_count == 0


# ---------------------------------------------------------------------------
# C. Original State Preservation (Cases 12–17)
# ---------------------------------------------------------------------------
def test_extract_and_capture_original_state_unit():
    """Cases 12 & 13: Capture helper extracts immutable persisted status without new results."""
    comp = ComparisonModel(
        id=uuid.uuid4(),
        name="State Capture Probe",
        provider="UFINET",
        month_previous=datetime.date(2026, 8, 1),
        month_current=datetime.date(2026, 9, 1),
        status=ComparisonStatusEnum.ERROR.value,
        results=_sample_results("FAIL", amount=-432692.63, engine_version="1.0.0", fp="e" * 64),
    )
    snap = capture_original_comparison_state(comp)
    assert snap.original_lifecycle_status == "ERROR"
    assert snap.original_financial_status == "FAIL"
    assert snap.original_engine_version == "1.0.0"
    assert snap.original_configuration_fingerprint == "e" * 64
    assert snap.had_prior_results is True

    assert extract_persisted_financial_status(None) == ("NOT_CALCULATED", False)
    assert extract_persisted_financial_status({"_snapshot": {}}) == ("NOT_CALCULATED", False)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "orig_fin,new_fin,new_amount,expected_change,expected_root_cause",
    [
        ("FAIL", "PASS", 1000.0, True, "RECALCULATION_STATUS_CHANGE"),
        ("PASS", "FAIL", 0.0, True, "RECALCULATION_STATUS_CHANGE"),
        ("PASS", "PASS", 1000.0, False, "NO_DIFFERENCE"),
        ("FAIL", "FAIL", 1000.0, False, "NO_DIFFERENCE"),
    ],
)
async def test_original_state_preserved_across_all_status_transitions(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    orig_fin: str,
    new_fin: str,
    new_amount: float,
    expected_change: bool,
    expected_root_cause: str,
):
    """
    Cases 12–16:
    Permitted recalculation (e.g., ERROR -> COMPLETADA) captures original_financial_status and
    original_lifecycle_status BEFORE calculation, never overwriting original status with new status.
    """
    prior_results = _sample_results(orig_fin, amount=1000.0, engine_version="1.0.0", fp="1" * 64)
    comp = await _create_comparison(
        db_session,
        provider=ProviderEnum.CLARO_FIJO,
        status=ComparisonStatusEnum.ERROR.value,
        results=prior_results,
    )

    def _mock_engine(*args, **kwargs):
        return {
            "SERVICIO DE DATOS": {
                "status": new_fin,
                "resultado_final": new_amount,
                "delta_motor": new_amount,
                "diferencia": 1000.0,
                "diferencia_absoluta": 0.0 if new_fin == "PASS" else 1000.0,
                "tolerancia_aplicada": 1.0,
                "marzo": {"activaciones": [], "cancelaciones": []},
                "abril": {"activaciones": [], "cancelaciones": []},
                "movements_evidence": {"total_evaluated": 0, "total_contributing": 0, "records": []},
            }
        }

    monkeypatch.setattr(calc_mod, "calculate_conciliation_for_provider", _mock_engine)

    use_case = CalculateComparisonUseCase(db_session)
    dto = await use_case.execute(comp.id)
    assert dto.status == ComparisonStatusEnum.COMPLETADA

    reval = (
        await db_session.execute(
            select(ComparisonRevalidationModel).where(ComparisonRevalidationModel.comparison_id == comp.id)
        )
    ).scalar_one()
    assert reval.original_lifecycle_status == "ERROR"
    assert reval.recalculated_lifecycle_status == "COMPLETADA"
    assert reval.original_financial_status == orig_fin
    assert reval.recalculated_financial_status == new_fin
    assert reval.has_financial_status_change is expected_change
    assert reval.primary_root_cause == expected_root_cause
    assert reval.differences_versus_original["original_financial_status"] == orig_fin
    assert reval.differences_versus_original["recalculated_financial_status"] == new_fin
    assert reval.differences_versus_original["original_engine_version"] == "1.0.0"
    assert reval.differences_versus_original["original_configuration_fingerprint"] == "1" * 64


@pytest.mark.asyncio
async def test_failed_persistence_transaction_rolls_back_comparison_state(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Case 17: If persistence fails during revalidation creation AFTER comp.results/comp.status are staged
    in memory, the entire DB transaction rolls back and preserves the original persisted record unchanged.
    """
    prior_results = _sample_results("FAIL", amount=-999.0, engine_version="1.0.0", fp="f" * 64)
    comp = await _create_comparison(
        db_session,
        provider=ProviderEnum.CLARO_FIJO,
        status=ComparisonStatusEnum.ERROR.value,
        results=prior_results,
    )
    comp_id = comp.id

    def _mock_engine(*args, **kwargs):
        return {
            "SERVICIO DE DATOS": {
                "status": "PASS",
                "resultado_final": 100.0,
                "delta_motor": 100.0,
                "diferencia": 100.0,
                "diferencia_absoluta": 0.0,
                "tolerancia_aplicada": 1.0,
                "marzo": {"activaciones": [], "cancelaciones": []},
                "abril": {"activaciones": [], "cancelaciones": []},
                "movements_evidence": {"total_evaluated": 0, "total_contributing": 0, "records": []},
            }
        }

    async def _fail_reval_create(self, revalidation):
        raise RuntimeError("Simulated persistence failure on revalidation insert")

    monkeypatch.setattr(calc_mod, "calculate_conciliation_for_provider", _mock_engine)
    monkeypatch.setattr(ComparisonRevalidationRepositoryImpl, "create", _fail_reval_create)

    use_case = CalculateComparisonUseCase(db_session)
    with pytest.raises(RuntimeError, match="Simulated persistence failure"):
        await use_case.execute(comp_id)

    db_session.expire_all()
    persisted = (
        await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp_id))
    ).scalar_one()
    assert persisted.status == ComparisonStatusEnum.ERROR.value
    assert persisted.results == prior_results


# ---------------------------------------------------------------------------
# D. Revalidation Immutability (Cases 18–20)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_revalidation_repository_append_only_and_sequence_preserved(db_session: AsyncSession):
    """
    Cases 18–20:
    - ComparisonRevalidationRepositoryImpl forbids update/delete.
    - Existing Revalidation #1 and #2 rows on a COMPLETADA comparison remain immutable
      and no #3 can be created via ordinary recalculation.
    """
    repo = ComparisonRevalidationRepositoryImpl(db_session)
    with pytest.raises(ImmutableRevalidationRecordError):
        await repo.update()
    with pytest.raises(ImmutableRevalidationRecordError):
        await repo.delete()

    comp = await _create_comparison(
        db_session,
        provider=ProviderEnum.UFINET,
        status=ComparisonStatusEnum.COMPLETADA.value,
        results=_sample_results("PASS", amount=432692.77, engine_version="1.2.0", fp="2" * 64),
    )
    rev1_id = uuid.uuid4()
    rev2_id = uuid.uuid4()
    for seq, rid, fp_char, st in [(1, rev1_id, "1", "FAIL"), (2, rev2_id, "2", "PASS")]:
        await repo.create(
            ComparisonRevalidationModel(
                id=rid,
                comparison_id=comp.id,
                revalidation_number=seq,
                revalidated_at=datetime.datetime(2026, 12, seq, 0, 0, 0, tzinfo=datetime.timezone.utc),
                engine_version="1.0.0" if seq == 1 else "1.2.0",
                engine_build_id="AUTHORITATIVE_HEAD",
                rules_version="1.0.0",
                parser_version="1.0.0",
                commercial_calendar_version="1.0.0",
                movement_contract_version="1.0.0",
                tolerance_model_version="1.2.0",
                tolerance_base_cop=1.00,
                annual_ipc_rate=0.0,
                configuration_fingerprint=fp_char * 64,
                input_files_digest="3" * 64,
                files_snapshot=[{"file_type": "BACKUP_JD", "sha256_checksum": "4" * 64}],
                original_lifecycle_status="COMPLETADA",
                recalculated_lifecycle_status="COMPLETADA",
                original_financial_status=st,
                recalculated_financial_status=st,
                has_financial_status_change=False,
                has_financial_difference=False,
                recalculated_results={},
                differences_versus_original={},
                primary_root_cause="NO_DIFFERENCE",
                secondary_root_causes=[],
                revalidation_reason=f"Existing record #{seq}",
                provenance="CALCULATE_COMPARISON_PIPELINE",
            )
        )
    await db_session.commit()
    comp_id = comp.id

    use_case = CalculateComparisonUseCase(db_session)
    with pytest.raises(HistoricalComparisonLockedError):
        await use_case.execute(comp_id)

    rows = await repo.list_by_comparison_id(comp_id)
    assert [(r.id, r.revalidation_number, r.configuration_fingerprint) for r in rows] == [
        (rev1_id, 1, "1" * 64),
        (rev2_id, 2, "2" * 64),
    ]
