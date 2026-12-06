"""
test_historical_revalidation_phase8b.py — Suite de pruebas de integración para la Fase 8B.
Verifica de forma exhaustiva:
1. Preflight refusals ante archivos no rastreados (untracked), modificados y staged con CERO mutaciones SQL.
2. Captura autoritativa del Git SHA bajo árbol 100% limpio (git status --porcelain == "").
3. Protección de clave foránea ON DELETE RESTRICT (prohibido cascade delete).
4. Inmutabilidad estricta de comparisons.results y comparisons.status.
5. Exactitud de conteo (36 revalidaciones).
6. Estado dual de 9212ee16 (histórico FAIL vs revalidado PASS).
7. Idempotencia técnica de procedencia.
8. Gobernanza append-only (ImmutableRevalidationRecordError ante UPDATE/DELETE).
9. Atomicidad transaccional del pipeline futuro.
"""
import os
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from scripts.persist_historical_revalidation_phase8b import (
    compute_differences,
    determine_root_cause,
    extract_overall_financial_status,
    verify_clean_working_tree_and_get_build_id,
)
from typing import AsyncGenerator
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from src.infrastructure.config.settings import settings

from src.domain.exceptions.revalidation_exceptions import (
    DirtyWorkingTreeError,
    ImmutableRevalidationRecordError,
)
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.comparison_revalidation_model import (
    ComparisonRevalidationModel,
)
from src.infrastructure.repositories.comparison_revalidation_repository_impl import (
    ComparisonRevalidationRepositoryImpl,
)


@pytest_asyncio.fixture
async def pg_session() -> AsyncGenerator[AsyncSession, None]:
    """Sesión conectada a la base de datos PostgreSQL real (teleco_db)."""
    engine = create_async_engine(settings.DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


# ---------------------------------------------------------------------------
# Test 1: Untracked file -> DirtyWorkingTreeError -> Zero SQL Mutations
# ---------------------------------------------------------------------------
def test_preflight_refuses_execution_when_working_tree_has_untracked_files(tmp_path):
    """
    Prueba formal del invariante:
    untracked file (??) -> DirtyWorkingTreeError -> CERO mutaciones SQL.
    """
    mock_run = MagicMock()
    # Simula la salida de `git status --porcelain` detectando un archivo untracked
    mock_run.side_effect = [
        MagicMock(stdout="?? untracked_probe.tmp\n"),  # git status --porcelain
    ]

    with patch("subprocess.run", mock_run):
        with pytest.raises(DirtyWorkingTreeError) as exc_info:
            verify_clean_working_tree_and_get_build_id(tmp_path)

        assert "REFUSAL TO EXECUTE" in str(exc_info.value)
        assert "untracked_probe.tmp" in str(exc_info.value)

    # Verifica que solo se llamó a git status y se abortó inmediatamente
    assert mock_run.call_count == 1
    assert mock_run.call_args[0][0] == ["git", "status", "--porcelain"]


# ---------------------------------------------------------------------------
# Test 2: Modified or staged files -> DirtyWorkingTreeError -> Zero SQL Mutations
# ---------------------------------------------------------------------------
def test_preflight_refuses_execution_when_working_tree_has_modified_or_staged_files(tmp_path):
    """
    Prueba formal:
    modified/staged file (M / A) -> DirtyWorkingTreeError -> CERO mutaciones SQL.
    """
    mock_run = MagicMock()
    mock_run.side_effect = [
        MagicMock(stdout=" M src/domain/services/calculation_engine.py\nA  new_file.py\n"),
    ]

    with patch("subprocess.run", mock_run):
        with pytest.raises(DirtyWorkingTreeError) as exc_info:
            verify_clean_working_tree_and_get_build_id(tmp_path)

        assert "REFUSAL TO EXECUTE" in str(exc_info.value)
        assert "calculation_engine.py" in str(exc_info.value)


# ---------------------------------------------------------------------------
# Test 3: Clean tree -> HEAD commit SHA captured
# ---------------------------------------------------------------------------
def test_preflight_captures_head_commit_sha_on_clean_tree(tmp_path):
    """
    Verifica que con git status --porcelain retornando salida vacía ("")
    se capture autoritativamente el commit SHA de 40 caracteres vía git rev-parse HEAD.
    """
    mock_run = MagicMock()
    expected_sha = "abcdef1234567890abcdef1234567890abcdef12"

    mock_run.side_effect = [
        MagicMock(stdout=""),           # git status --porcelain
        MagicMock(returncode=0),        # git diff --quiet
        MagicMock(returncode=0),        # git diff --cached --quiet
        MagicMock(stdout=expected_sha), # git rev-parse HEAD
    ]

    with patch("subprocess.run", mock_run):
        sha = verify_clean_working_tree_and_get_build_id(tmp_path)
        assert sha == expected_sha


# ---------------------------------------------------------------------------
# Test 4: Foreign Key prevents cascade delete (ON DELETE RESTRICT)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_foreign_key_prevents_cascade_delete(pg_session: AsyncSession):
    """
    Verifica que la clave foránea ON DELETE RESTRICT impida físicamente
    eliminar una comparación si posee registros en comparison_revalidations.
    """
    # Buscar una comparación con revalidación asociada
    stmt = (
        select(ComparisonModel)
        .join(ComparisonRevalidationModel, ComparisonRevalidationModel.comparison_id == ComparisonModel.id)
        .limit(1)
    )
    res = await pg_session.execute(stmt)
    comp = res.scalar_one_or_none()

    if comp:
        # Intentar eliminar directamente la fila en comparisons
        with pytest.raises(IntegrityError):
            await pg_session.execute(
                delete(ComparisonModel).where(ComparisonModel.id == comp.id)
            )
            await pg_session.flush()
        await pg_session.rollback()


# ---------------------------------------------------------------------------
# Test 5: Historical Immutability Guarantee
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_historical_immutability_guarantee(pg_session: AsyncSession):
    """
    Verifica que las 36 comparaciones históricas certificadas en la Fase 8B
    mantengan intacto su estado 'COMPLETADA' y sus resultados, y que toda
    comparación completada posea al menos un registro de revalidación.
    """
    res_total = await pg_session.execute(select(func.count(ComparisonModel.id)))
    total_comparisons = res_total.scalar()

    res_completed = await pg_session.execute(
        select(func.count(ComparisonModel.id)).where(ComparisonModel.status == "COMPLETADA")
    )
    completed_count = res_completed.scalar()

    # Todas las 36 comparaciones de la cohorte Fase 8B siguen completadas y con results no nulos
    res_phase8b_completed = await pg_session.execute(
        select(func.count(func.distinct(ComparisonModel.id)))
        .join(
            ComparisonRevalidationModel,
            ComparisonRevalidationModel.comparison_id == ComparisonModel.id,
        )
        .where(
            ComparisonRevalidationModel.provenance == "AUTHORITATIVE_SHADOW_PIPELINE",
            ComparisonModel.status == "COMPLETADA",
            ComparisonModel.results.is_not(None),
        )
    )
    assert res_phase8b_completed.scalar() == 36

    # Toda comparación completada en BD cuenta con trazabilidad de revalidación
    res_distinct_reval = await pg_session.execute(
        select(func.count(func.distinct(ComparisonRevalidationModel.comparison_id)))
    )
    assert completed_count >= 36
    assert total_comparisons >= completed_count
    assert res_distinct_reval.scalar() == completed_count


# ---------------------------------------------------------------------------
# Test 6: Exact Revalidation Counts
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_exact_revalidation_counts(pg_session: AsyncSession):
    """
    Verifica que la cohorte autoritativa de Fase 8B (provenance='AUTHORITATIVE_SHADOW_PIPELINE')
    conserve exactamente 36 registros (35 sin cambio de estado global, 1 con cambio: 9212ee16),
    sin depender de conteos mutables de comparaciones cargadas posteriormente.
    """
    res_backfill = await pg_session.execute(
        select(func.count(ComparisonRevalidationModel.id)).where(
            ComparisonRevalidationModel.provenance == "AUTHORITATIVE_SHADOW_PIPELINE"
        )
    )
    assert res_backfill.scalar() == 36

    # 35 sin cambio de resultado financiero global, 1 con cambio (9212ee16)
    res_changes = await pg_session.execute(
        select(func.count(ComparisonRevalidationModel.id)).where(
            ComparisonRevalidationModel.provenance == "AUTHORITATIVE_SHADOW_PIPELINE",
            ComparisonRevalidationModel.has_financial_status_change.is_(True),
        )
    )
    assert res_changes.scalar() == 1

    # Todos los registros posteriores de pipeline mantienen revalidation_number >= 1
    res_min_num = await pg_session.execute(
        select(func.min(ComparisonRevalidationModel.revalidation_number))
    )
    assert (res_min_num.scalar() or 0) >= 1

    res_total = await pg_session.execute(select(func.count(ComparisonRevalidationModel.id)))
    assert res_total.scalar() >= 36


# ---------------------------------------------------------------------------
# Test 7: Case 9212ee16 Dual State
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_case_9212ee16_dual_state(pg_session: AsyncSession):
    """
    Verifica que para 9212ee16:
    - comparisons.results mantiene su resultado histórico 'FAIL'.
    - comparison_revalidations registra original_financial_status = 'FAIL' y recalculated_financial_status = 'PASS'.
    """
    stmt_comp = select(ComparisonModel).where(
        ComparisonModel.id == uuid.UUID("9212ee16-713f-4332-ac6d-febb7f81621a")
    )
    res_comp = await pg_session.execute(stmt_comp)
    comp = res_comp.scalar_one_or_none()
    assert comp is not None
    assert comp.results["DATOS"]["status"] == "FAIL"

    stmt_reval = select(ComparisonRevalidationModel).where(
        ComparisonRevalidationModel.comparison_id == comp.id
    )
    res_reval = await pg_session.execute(stmt_reval)
    reval = res_reval.scalar_one_or_none()
    assert reval is not None
    assert reval.original_financial_status == "FAIL"
    assert reval.recalculated_financial_status == "PASS"
    assert reval.has_financial_status_change is True
    assert reval.primary_root_cause == "LEGACY_PARTIAL_CONTINUATION_DEFECT"


# ---------------------------------------------------------------------------
# Test 8: Technical Idempotency
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_technical_idempotency(pg_session: AsyncSession):
    """
    Verifica que insertar un registro con la misma tupla de procedencia
    (comparison_id, configuration_fingerprint, input_files_digest)
    sea rechazado por el índice único de unicidad técnica.
    """
    stmt = select(ComparisonRevalidationModel).limit(1)
    res = await pg_session.execute(stmt)
    existing = res.scalar_one_or_none()
    assert existing is not None

    duplicate = ComparisonRevalidationModel(
        id=uuid.uuid4(),
        comparison_id=existing.comparison_id,
        revalidation_number=99,
        revalidated_at=datetime.now(timezone.utc),
        engine_version=existing.engine_version,
        engine_build_id=existing.engine_build_id,
        rules_version=existing.rules_version,
        parser_version=existing.parser_version,
        commercial_calendar_version=existing.commercial_calendar_version,
        movement_contract_version=existing.movement_contract_version,
        tolerance_model_version=existing.tolerance_model_version,
        tolerance_base_cop=existing.tolerance_base_cop,
        annual_ipc_rate=existing.annual_ipc_rate,
        annual_ipc_config_id=existing.annual_ipc_config_id,
        configuration_fingerprint=existing.configuration_fingerprint,
        input_files_digest=existing.input_files_digest,
        files_snapshot=existing.files_snapshot,
        original_lifecycle_status=existing.original_lifecycle_status,
        recalculated_lifecycle_status=existing.recalculated_lifecycle_status,
        original_financial_status=existing.original_financial_status,
        recalculated_financial_status=existing.recalculated_financial_status,
        has_financial_status_change=existing.has_financial_status_change,
        has_financial_difference=existing.has_financial_difference,
        recalculated_results=existing.recalculated_results,
        differences_versus_original=existing.differences_versus_original,
        primary_root_cause=existing.primary_root_cause,
        secondary_root_causes=existing.secondary_root_causes,
        revalidation_reason="Duplicate probe",
        provenance="IDEMPOTENCY_TEST",
    )

    pg_session.add(duplicate)
    with pytest.raises(IntegrityError):
        await pg_session.flush()
    await pg_session.rollback()


# ---------------------------------------------------------------------------
# Test 9: Repository is Strictly Append-Only (Immutable Records)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_revalidation_records_are_strictly_append_only_and_immutable(db_session: AsyncSession):
    """
    Verifica que el repositorio de revalidaciones lance ImmutableRevalidationRecordError
    ante cualquier intento de invocar update() o delete().
    """
    repo = ComparisonRevalidationRepositoryImpl(db_session)

    with pytest.raises(ImmutableRevalidationRecordError):
        await repo.update()

    with pytest.raises(ImmutableRevalidationRecordError):
        await repo.delete()


# ---------------------------------------------------------------------------
# Test 10: Atomic Future Pipeline
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_atomic_future_pipeline(pg_session: AsyncSession):
    """
    Simula una transacción atómica donde falla la inserción de la revalidación
    y verifica que el rollback impida que la comparación quede inconsistente.
    """
    comp_id = uuid.uuid4()
    dummy_comp = ComparisonModel(
        id=comp_id,
        name="Test Atomic Pipeline",
        provider="CW",
        month_previous=datetime(2026, 3, 1).date(),
        month_current=datetime(2026, 4, 1).date(),
        status="BORRADOR",
        version=1,
    )
    pg_session.add(dummy_comp)
    await pg_session.flush()

    # Simular fallo en revalidación (violación de NOT NULL en primary_root_cause)
    invalid_reval = ComparisonRevalidationModel(
        id=uuid.uuid4(),
        comparison_id=comp_id,
        revalidation_number=1,
        revalidated_at=datetime.now(timezone.utc),
        engine_version="1.0.0",
        engine_build_id="test",
        rules_version="1.0.0",
        parser_version="1.0.0",
        commercial_calendar_version="1.0.0",
        movement_contract_version="1.0.0",
        tolerance_model_version="1.2.0",
        tolerance_base_cop=1.00,
        annual_ipc_rate=0.0,
        configuration_fingerprint="fp_atomic",
        input_files_digest="dig_atomic",
        files_snapshot=[{"test": "val"}],
        original_lifecycle_status="BORRADOR",
        recalculated_lifecycle_status="COMPLETADA",
        original_financial_status="PASS",
        recalculated_financial_status="PASS",
        primary_root_cause=None,
        secondary_root_causes=[],
        revalidation_reason="Atomic test probe",
        provenance="TEST",
    )
    pg_session.add(invalid_reval)
    with pytest.raises(Exception):
        await pg_session.flush()

    # Rollback de la transacción completa
    await pg_session.rollback()

    # Verificar que la comparación NO quedó persistida
    res = await pg_session.execute(
        select(ComparisonModel).where(ComparisonModel.id == comp_id)
    )
    assert res.scalar_one_or_none() is None


# ---------------------------------------------------------------------------
# Test 11: Isolated In-Memory Revalidation Immutability (Zero Production DB Dependency)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_isolated_revalidation_preserves_original_comparison_immutability(
    db_session: AsyncSession,
):
    """
    Prueba determinística en sesión aislada en memoria (sin dependencia de BD productiva):
    Agregar un registro append-only en comparison_revalidations preserva intactos
    comparisons.results y comparisons.status originales.
    """
    comp_id = uuid.uuid4()
    orig_results = {"MIXTO": {"status": "FAIL", "diferencia": 41351.64, "resultado_final": -41351.64}}
    comp = ComparisonModel(
        id=comp_id,
        name="Isolated Revalidation Immutability Test",
        provider="CW",
        month_previous=datetime(2026, 7, 1).date(),
        month_current=datetime(2026, 8, 1).date(),
        status="COMPLETADA",
        results=orig_results,
        version=1,
        is_deleted=False,
    )
    db_session.add(comp)
    await db_session.flush()

    reval = ComparisonRevalidationModel(
        id=uuid.uuid4(),
        comparison_id=comp_id,
        revalidation_number=1,
        revalidated_at=datetime.now(timezone.utc),
        engine_version="1.0.0",
        engine_build_id="isolated_test_sha",
        rules_version="1.0.0",
        parser_version="1.0.0",
        commercial_calendar_version="1.0.0",
        movement_contract_version="1.0.0",
        tolerance_model_version="1.2.0",
        tolerance_base_cop=1.00,
        annual_ipc_rate=0.0,
        configuration_fingerprint="fp_isolated_1",
        input_files_digest="dig_isolated_1",
        files_snapshot=[{"file_type": "BACKUP_JD", "sha256_checksum": "abc"}],
        original_lifecycle_status="COMPLETADA",
        recalculated_lifecycle_status="COMPLETADA",
        original_financial_status="FAIL",
        recalculated_financial_status="PASS",
        has_financial_status_change=True,
        has_financial_difference=True,
        recalculated_results={"MIXTO": {"status": "PASS", "diferencia": 41351.64, "resultado_final": 41351.65}},
        differences_versus_original={"MIXTO": {"delta_diff_cop": 82703.29}},
        primary_root_cause="BILLING_START_DATE_SEMANTICS",
        secondary_root_causes=[],
        revalidation_reason="Isolated immutability test",
        provenance="ISOLATED_TEST",
    )
    db_session.add(reval)
    await db_session.commit()

    # Re-consultar ambas filas tras commit
    persisted_comp = (
        await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp_id))
    ).scalar_one()
    persisted_reval = (
        await db_session.execute(
            select(ComparisonRevalidationModel).where(ComparisonRevalidationModel.comparison_id == comp_id)
        )
    ).scalar_one()

    assert persisted_comp.status == "COMPLETADA"
    assert persisted_comp.results == orig_results
    assert persisted_reval.original_financial_status == "FAIL"
    assert persisted_reval.recalculated_financial_status == "PASS"
    assert persisted_reval.recalculated_results["MIXTO"]["status"] == "PASS"
