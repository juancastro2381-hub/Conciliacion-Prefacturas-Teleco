"""
Integration & Concurrency Tests — Full Historical Comparison Lifecycle Protection.
All tests run exclusively against isolated in-memory SQLite (`db_session`), temporary disk
directories (`tmp_path`), and FastAPI ASGI transport; zero operations touch operational
PostgreSQL (`teleco_db`) or repository `uploaded_files/`.
"""
import asyncio
import copy
import datetime
import hashlib
import os
import shutil
import threading
import uuid
from pathlib import Path
from typing import Any, Optional

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from main import app
from src.application.dtos.inventory_snapshot_dto import CreateInventorySnapshotDTO
from src.application.use_cases.comparisons import calculate_comparison as calc_mod
from src.application.use_cases.comparisons.calculate_comparison import CalculateComparisonUseCase
from src.application.use_cases.comparisons.create_inventory_snapshot import CreateInventorySnapshotUseCase
from src.application.use_cases.comparisons.delete_comparison import DeleteComparisonUseCase
from src.application.use_cases.comparisons.upload_comparison_file import UploadComparisonFileUseCase
from src.domain.entities.comparison import Comparison
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.storage_type_enum import StorageTypeEnum
from src.domain.exceptions.revalidation_exceptions import (
    ComparisonProcessingLockedError,
    HistoricalComparisonLockedError,
)
from src.domain.services.calculation_snapshot import compute_file_sha256
from src.domain.services.comparison_lifecycle_policy import (
    ComparisonLifecyclePolicy,
    comparison_execution_locks,
    lock_and_load_active_comparison,
)
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel
from src.infrastructure.database.models.inventory_snapshot_item_model import InventorySnapshotItemModel  # noqa: F401
from src.infrastructure.database.models.inventory_snapshot_model import InventorySnapshotModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.presentation.api.dependencies import (
    get_calculate_comparison_use_case,
    get_create_inventory_snapshot_use_case,
    get_delete_comparison_use_case,
    get_upload_comparison_file_use_case,
)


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
CLARO_MARZO = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
CLARO_ABRIL = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
BACKUP_ABRIL = str(DOCS_DIR / "BackUp JD 20260430.xlsx")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def _seed_isolated_comparison(
    session: AsyncSession,
    tmp_path: Path,
    status: str,
    provider: ProviderEnum = ProviderEnum.CLARO_FIJO,
    results: Optional[dict[str, Any]] = None,
    attach_backup: bool = True,
    with_revalidation: bool = False,
) -> tuple[ComparisonModel, dict[str, Path]]:
    comp_id = uuid.uuid4()
    comp_dir = tmp_path / "uploaded_files" / str(comp_id)
    comp_dir.mkdir(parents=True, exist_ok=True)

    file_specs = [
        ("PREFACTURA_PREV", CLARO_MARZO, f"PREFACTURA_PREV_{Path(CLARO_MARZO).name}"),
        ("PREFACTURA_CURR", CLARO_ABRIL, f"PREFACTURA_CURR_{Path(CLARO_ABRIL).name}"),
    ]
    if attach_backup:
        file_specs.append(("BACKUP_JD", BACKUP_ABRIL, f"BACKUP_JD_{Path(BACKUP_ABRIL).name}"))

    comp = ComparisonModel(
        id=comp_id,
        name=f"Lifecycle Test {provider.value} ({status})",
        provider=provider.value,
        month_previous=datetime.date(2026, 3, 1),
        month_current=datetime.date(2026, 4, 1),
        status=status,
        results=copy.deepcopy(results) if results is not None else None,
        completed_at=datetime.datetime(2026, 11, 30, 9, 0, 0, tzinfo=datetime.timezone.utc)
        if status == ComparisonStatusEnum.COMPLETADA.value
        else None,
        version=1,
        is_deleted=False,
    )
    session.add(comp)
    await session.flush()

    local_paths: dict[str, Path] = {}
    for ftype, src_path, dest_name in file_specs:
        dest_path = comp_dir / dest_name
        shutil.copyfile(src_path, dest_path)
        local_paths[ftype] = dest_path
        session.add(
            UploadedFileModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                file_type=ftype,
                file_name=Path(src_path).name,
                original_file_name=Path(src_path).name,
                file_path=os.path.join("uploaded_files", str(comp_id), dest_name),
                file_size=dest_path.stat().st_size,
                checksum=_sha256_bytes(dest_path.read_bytes()),
                storage_type=StorageTypeEnum.LOCAL.value,
            )
        )

    if with_revalidation:
        session.add(
            ComparisonRevalidationModel(
                id=uuid.uuid4(),
                comparison_id=comp.id,
                revalidation_number=1,
                revalidated_at=datetime.datetime(2026, 11, 30, 9, 0, 0, tzinfo=datetime.timezone.utc),
                engine_version="1.2.0",
                engine_build_id="AUTHORITATIVE_HEAD",
                rules_version="1.0.0",
                parser_version="1.0.0",
                commercial_calendar_version="1.0.0",
                movement_contract_version="1.0.0",
                tolerance_model_version="1.2.0",
                tolerance_base_cop=1.00,
                annual_ipc_rate=0.0,
                configuration_fingerprint="a" * 64,
                input_files_digest="b" * 64,
                files_snapshot=[{"file_type": "BACKUP_JD", "sha256_checksum": "c" * 64}],
                original_lifecycle_status="COMPLETADA",
                recalculated_lifecycle_status="COMPLETADA",
                original_financial_status="PASS",
                recalculated_financial_status="PASS",
                has_financial_status_change=False,
                has_financial_difference=False,
                recalculated_results=copy.deepcopy(results or {}),
                differences_versus_original={},
                primary_root_cause="NO_DIFFERENCE",
                secondary_root_causes=[],
                revalidation_reason="Historical baseline",
                provenance="CALCULATE_COMPARISON_PIPELINE",
            )
        )

    await session.commit()
    return comp, local_paths


# ---------------------------------------------------------------------------
# A. COMPLETADA Comparison Full Protection
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_completada_blocks_recalculation_file_replacement_new_association_deletion_and_snapshots(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)

    original_results = {
        "SERVICIO DE DATOS": {"status": "PASS", "resultado_final": 178344.16, "diferencia": 178344.16},
        "_snapshot": {"engine_version": "1.2.0", "configuration_fingerprint": "f" * 64},
    }
    comp, local_paths = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.COMPLETADA.value,
        results=original_results,
        attach_backup=True,
        with_revalidation=True,
    )
    comp_id = comp.id
    backup_before_bytes = local_paths["BACKUP_JD"].read_bytes()
    backup_before_meta = (
        await db_session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comp_id,
                UploadedFileModel.file_type == "BACKUP_JD",
            )
        )
    ).scalar_one()
    orig_file_id = backup_before_meta.id
    orig_file_size = backup_before_meta.file_size
    orig_uploaded_at = backup_before_meta.uploaded_at
    same_filename = backup_before_meta.file_name

    # Guard on direct deletion / detachment helper
    with pytest.raises(HistoricalComparisonLockedError) as del_exc:
        ComparisonLifecyclePolicy.assert_can_delete_or_detach_file(comp_id, comp.status)
    assert del_exc.value.error_code == "HISTORICAL_COMPARISON_LOCKED"

    # Override FastAPI use-case dependencies to point to isolated in-memory session
    app.dependency_overrides[get_calculate_comparison_use_case] = lambda: CalculateComparisonUseCase(db_session)
    app.dependency_overrides[get_upload_comparison_file_use_case] = lambda: UploadComparisonFileUseCase(db_session)
    app.dependency_overrides[get_create_inventory_snapshot_use_case] = lambda: CreateInventorySnapshotUseCase(db_session)

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Recalculation rejected (with bypass params/body ignored)
            resp_calc = await client.post(
                f"/api/v1/comparisons/{comp_id}/calculate?force=true&override=true&allow_recalculation=true",
                json={"force": True, "allow_recalculation": True},
            )
            assert resp_calc.status_code == 409
            assert resp_calc.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"
            assert resp_calc.json()["detail"]["status"] == "COMPLETADA"

            # 2a. File replacement with DIFFERENT filename rejected -> 409
            resp_replace_diff = await client.post(
                f"/api/v1/comparisons/{comp_id}/files?file_type=BACKUP_JD&force=true",
                files={"file": ("Tampered_Backup.xlsx", b"PK\x03\x04TAMPERED", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            assert resp_replace_diff.status_code == 409
            assert resp_replace_diff.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"

            # 2b. File replacement with EXACT SAME filename rejected -> 409 (original disk file NOT overwritten or deleted)
            resp_replace_same = await client.post(
                f"/api/v1/comparisons/{comp_id}/files?file_type=BACKUP_JD",
                files={"file": (same_filename, b"PK\x03\x04OVERWRITTEN_SAME_NAME", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            assert resp_replace_same.status_code == 409
            assert resp_replace_same.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"

            # 3. Inventory snapshot / new evidence association rejected -> 409
            resp_snap = await client.post(
                f"/api/v1/comparisons/{comp_id}/snapshots?force=true",
                json={"snapshot_name": "Unauthorized Late Snapshot"},
            )
            assert resp_snap.status_code == 409
            assert resp_snap.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"

            # 4. File delete endpoint is non-existent (405 Method Not Allowed)
            resp_del = await client.delete(f"/api/v1/comparisons/{comp_id}/files/BACKUP_JD")
            assert resp_del.status_code == 405
    finally:
        app.dependency_overrides.clear()

    # Verify disk contents unchanged and no tampered file created
    assert local_paths["BACKUP_JD"].exists()
    assert local_paths["BACKUP_JD"].read_bytes() == backup_before_bytes
    assert not (tmp_path / "uploaded_files" / str(comp_id) / "BACKUP_JD_Tampered_Backup.xlsx").exists()

    # Verify DB metadata, results, status, snapshot, revalidations, logs unchanged
    db_session.expire_all()
    persisted = (
        await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp_id))
    ).scalar_one()
    assert persisted.status == ComparisonStatusEnum.COMPLETADA.value
    assert persisted.results == original_results

    backup_after_meta = (
        await db_session.execute(select(UploadedFileModel).where(UploadedFileModel.id == orig_file_id))
    ).scalar_one()
    assert backup_after_meta.file_size == orig_file_size
    assert backup_after_meta.uploaded_at == orig_uploaded_at

    assert (
        await db_session.execute(
            select(func.count(ComparisonRevalidationModel.id)).where(
                ComparisonRevalidationModel.comparison_id == comp_id
            )
        )
    ).scalar_one() == 1
    assert (
        await db_session.execute(
            select(func.count(InventorySnapshotModel.id)).where(InventorySnapshotModel.comparison_id == comp_id)
        )
    ).scalar_one() == 0
    assert (
        await db_session.execute(
            select(func.count(ComparisonLogModel.id)).where(ComparisonLogModel.comparison_id == comp_id)
        )
    ).scalar_one() == 0


@pytest.mark.asyncio
async def test_completada_without_backup_blocks_new_file_association(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """Uploading an unattached file_type onto a COMPLETADA comparison is also blocked (409)."""
    monkeypatch.chdir(tmp_path)
    comp, _ = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.COMPLETADA.value,
        results={"_snapshot": {"engine_version": "1.2.0"}},
        attach_backup=False,
    )
    comp_id = comp.id

    app.dependency_overrides[get_upload_comparison_file_use_case] = lambda: UploadComparisonFileUseCase(db_session)
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                f"/api/v1/comparisons/{comp_id}/files?file_type=BACKUP_JD",
                files={"file": ("Late_Backup.xlsx", b"PK\x03\x04NEW_EVIDENCE", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            assert resp.status_code == 409
            assert resp.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"
    finally:
        app.dependency_overrides.clear()

    assert not (tmp_path / "uploaded_files" / str(comp_id) / "BACKUP_JD_Late_Backup.xlsx").exists()
    files_after = (
        await db_session.execute(
            select(UploadedFileModel).where(UploadedFileModel.comparison_id == comp_id)
        )
    ).scalars().all()
    assert len(files_after) == 2


# ---------------------------------------------------------------------------
# B. PROCESANDO Protection & Concurrency Guarantees
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_procesando_blocks_recalculation_upload_replacement_and_snapshots(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    comp, local_paths = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.PROCESANDO.value,
        results=None,
    )
    comp_id = comp.id
    orig_bytes = local_paths["PREFACTURA_CURR"].read_bytes()

    app.dependency_overrides[get_calculate_comparison_use_case] = lambda: CalculateComparisonUseCase(db_session)
    app.dependency_overrides[get_upload_comparison_file_use_case] = lambda: UploadComparisonFileUseCase(db_session)
    app.dependency_overrides[get_create_inventory_snapshot_use_case] = lambda: CreateInventorySnapshotUseCase(db_session)

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            r_calc = await client.post(f"/api/v1/comparisons/{comp_id}/calculate")
            assert r_calc.status_code == 409
            assert r_calc.json()["detail"]["error_code"] == "COMPARISON_PROCESSING_LOCKED"

            r_upload = await client.post(
                f"/api/v1/comparisons/{comp_id}/files?file_type=PREFACTURA_CURR",
                files={"file": ("Concurrent_Edit.xlsx", b"PK\x03\x04CONCURRENT", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            assert r_upload.status_code == 409
            assert r_upload.json()["detail"]["error_code"] == "COMPARISON_PROCESSING_LOCKED"

            r_snap = await client.post(
                f"/api/v1/comparisons/{comp_id}/snapshots",
                json={"snapshot_name": "Concurrent Snapshot"},
            )
            assert r_snap.status_code == 409
            assert r_snap.json()["detail"]["error_code"] == "COMPARISON_PROCESSING_LOCKED"
    finally:
        app.dependency_overrides.clear()

    assert local_paths["PREFACTURA_CURR"].read_bytes() == orig_bytes
    assert not (tmp_path / "uploaded_files" / str(comp_id) / "PREFACTURA_CURR_Concurrent_Edit.xlsx").exists()


@pytest.mark.asyncio
async def test_concurrent_recalculation_and_upload_interleaving_blocked(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Verifies:
    1. Simultaneous recalculation while calculation is in-flight is rejected with COMPARISON_PROCESSING_LOCKED.
    2. External file replacement while calculation is in-flight is rejected with COMPARISON_PROCESSING_LOCKED.
    3. Calculation while file replacement holds the execution lock is rejected with COMPARISON_PROCESSING_LOCKED.
    """
    monkeypatch.chdir(tmp_path)
    comp, local_paths = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.BORRADOR.value,
    )
    comp_id = comp.id
    orig_backup_bytes = local_paths["BACKUP_JD"].read_bytes()

    use_case_calc_1 = CalculateComparisonUseCase(db_session)
    use_case_calc_2 = CalculateComparisonUseCase(db_session)
    use_case_upload = UploadComparisonFileUseCase(db_session)

    with comparison_execution_locks.acquire(comp_id, operation="recalculation"):
        # While active calculation owns the lock:
        # 1) Second recalculation must fail immediately
        with pytest.raises(ComparisonProcessingLockedError) as exc_calc2:
            await use_case_calc_2.execute(comp_id)
        assert exc_calc2.value.error_code == "COMPARISON_PROCESSING_LOCKED"

        # 2) External file replacement must fail immediately
        stage = tmp_path / "stage_concurrent.xlsx"
        stage.write_bytes(b"PK\x03\x04INFLIGHT_UPLOAD")
        with pytest.raises(ComparisonProcessingLockedError) as exc_up:
            await use_case_upload.execute(
                comparison_id=comp_id,
                file_type="BACKUP_JD",
                file_name="Inflight_Replace.xlsx",
                file_path=os.path.join("uploaded_files", str(comp_id), "BACKUP_JD_Inflight_Replace.xlsx"),
                file_size=19,
                staging_file_path=str(stage),
            )
        assert exc_up.value.error_code == "COMPARISON_PROCESSING_LOCKED"

    # Reverse direction: while active file upload owns lock, calculation cannot start
    with comparison_execution_locks.acquire(comp_id, operation="file_upload"):
        with pytest.raises(ComparisonProcessingLockedError) as exc_calc_during_up:
            await use_case_calc_1.execute(comp_id)
        assert exc_calc_during_up.value.error_code == "COMPARISON_PROCESSING_LOCKED"

    # Verify original file and BORRADOR state remain completely uncorrupted after conflicts
    assert local_paths["BACKUP_JD"].read_bytes() == orig_backup_bytes
    assert not (tmp_path / "uploaded_files" / str(comp_id) / "BACKUP_JD_Inflight_Replace.xlsx").exists()
    persisted = (
        await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp_id))
    ).scalar_one()
    assert persisted.status == ComparisonStatusEnum.BORRADOR.value


@pytest.mark.asyncio
async def test_postgres_for_update_nowait_contention_maps_to_processing_locked(db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch):
    """Verifies PostgreSQL SQLSTATE 55P03 (LockNotAvailableError) rolls back and raises COMPARISON_PROCESSING_LOCKED."""

    class _FakePgLockNotAvailable(Exception):
        sqlstate = "55P03"

    async def _fail_execute(*args, **kwargs):
        raise OperationalError("SELECT ... FOR UPDATE NOWAIT", {}, _FakePgLockNotAvailable("could not obtain lock on row"))

    monkeypatch.setattr(db_session, "execute", _fail_execute)

    with pytest.raises(ComparisonProcessingLockedError) as exc_info:
        await lock_and_load_active_comparison(db_session, uuid.uuid4(), operation="recalculation")
    assert exc_info.value.error_code == "COMPARISON_PROCESSING_LOCKED"


# ---------------------------------------------------------------------------
# C & D. BORRADOR / ERROR Supported Operations & Upload Rollback Restoration
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
@pytest.mark.parametrize("initial_status", [ComparisonStatusEnum.BORRADOR.value, ComparisonStatusEnum.ERROR.value])
async def test_borrador_and_error_support_upload_replace_snapshot_calculate_then_lock(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    initial_status: str,
):
    monkeypatch.chdir(tmp_path)
    comp, local_paths = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=initial_status,
        results={"SERVICIO DE DATOS": {"status": "FAIL", "resultado_final": 0.0}}
        if initial_status == ComparisonStatusEnum.ERROR.value
        else None,
    )
    comp_id = comp.id
    replacement_bytes = Path(BACKUP_ABRIL).read_bytes()

    app.dependency_overrides[get_calculate_comparison_use_case] = lambda: CalculateComparisonUseCase(db_session)
    app.dependency_overrides[get_upload_comparison_file_use_case] = lambda: UploadComparisonFileUseCase(db_session)
    app.dependency_overrides[get_create_inventory_snapshot_use_case] = lambda: CreateInventorySnapshotUseCase(db_session)

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. File replacement succeeds while BORRADOR / ERROR
            r_up = await client.post(
                f"/api/v1/comparisons/{comp_id}/files?file_type=BACKUP_JD",
                files={"file": ("Replaced_BackUp_JD.xlsx", replacement_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            assert r_up.status_code == 201
            assert r_up.json()["file_name"] == "Replaced_BackUp_JD.xlsx"

            # 2. Snapshot association succeeds while BORRADOR / ERROR
            r_snap = await client.post(
                f"/api/v1/comparisons/{comp_id}/snapshots",
                json={"snapshot_name": "Eligible Snapshot"},
            )
            assert r_snap.status_code == 201

            # 3. Calculation succeeds and transitions to COMPLETADA
            r_calc = await client.post(f"/api/v1/comparisons/{comp_id}/calculate")
            assert r_calc.status_code == 200
            assert r_calc.json()["status"] == "COMPLETADA"

            # 4. Now COMPLETADA -> upload & recalculate are permanently locked
            r_up_after = await client.post(
                f"/api/v1/comparisons/{comp_id}/files?file_type=BACKUP_JD",
                files={"file": ("Post_Close.xlsx", replacement_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            assert r_up_after.status_code == 409
            assert r_up_after.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"

            r_calc_after = await client.post(f"/api/v1/comparisons/{comp_id}/calculate")
            assert r_calc_after.status_code == 409
            assert r_calc_after.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_upload_db_commit_failure_rolls_back_metadata_and_restores_disk_file(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Case D: When DB commit fails during same-filename replacement on an eligible BORRADOR comparison,
    both SQLite DB metadata AND original disk bytes are restored cleanly without leaving tampered content.
    """
    monkeypatch.chdir(tmp_path)
    comp, local_paths = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.BORRADOR.value,
    )
    comp_id = comp.id
    existing_dest = local_paths["BACKUP_JD"]
    original_bytes = existing_dest.read_bytes()
    original_size = len(original_bytes)

    staging_file = tmp_path / "tamper_commit_fail.xlsx"
    staging_file.write_bytes(b"PK\x03\x04SHOULD_ROLLBACK_COMPLETELY")

    async def _fail_commit():
        raise RuntimeError("Simulated DB commit failure on upload")

    monkeypatch.setattr(db_session, "commit", _fail_commit)

    use_case = UploadComparisonFileUseCase(db_session)
    with pytest.raises(RuntimeError, match="Simulated DB commit failure"):
        await use_case.execute(
            comparison_id=comp_id,
            file_type="BACKUP_JD",
            file_name=Path(BACKUP_ABRIL).name,
            file_path=os.path.join("uploaded_files", str(comp_id), existing_dest.name),
            file_size=staging_file.stat().st_size,
            staging_file_path=str(staging_file),
        )

    # Restore real commit so session can query cleanly
    monkeypatch.undo()
    db_session.expire_all()

    # Original file on disk must have exact pre-failure bytes
    assert existing_dest.exists()
    assert existing_dest.read_bytes() == original_bytes

    # Original DB record metadata must still reflect original size & zero extra logs
    db_file = (
        await db_session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comp_id,
                UploadedFileModel.file_type == "BACKUP_JD",
            )
        )
    ).scalar_one()
    assert db_file.file_size == original_size
    log_count = (
        await db_session.execute(
            select(func.count(ComparisonLogModel.id)).where(ComparisonLogModel.comparison_id == comp_id)
        )
    ).scalar_one()
    assert log_count == 0


# ---------------------------------------------------------------------------
# E. H-01 — Historical Soft-Delete & Repository Update Protection
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_soft_delete_rejected_on_completada_and_procesando_including_bypass_and_repo(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    comp_done, _ = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.COMPLETADA.value,
        results={"SERVICIO DE DATOS": {"status": "PASS", "resultado_final": 100.0}},
    )
    comp_proc, _ = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.PROCESANDO.value,
    )
    done_id, proc_id = comp_done.id, comp_proc.id

    repo = ComparisonRepositoryImpl(db_session)
    use_case_del = DeleteComparisonUseCase(repo)
    app.dependency_overrides[get_delete_comparison_use_case] = lambda: use_case_del

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            r_done = await client.delete(f"/api/v1/comparisons/{done_id}?force=true&override=true")
            assert r_done.status_code == 409
            assert r_done.json()["detail"]["error_code"] == "HISTORICAL_COMPARISON_LOCKED"
            assert not db_session.in_transaction()

            r_proc = await client.delete(f"/api/v1/comparisons/{proc_id}?force=true")
            assert r_proc.status_code == 409
            assert r_proc.json()["detail"]["error_code"] == "COMPARISON_PROCESSING_LOCKED"
            assert not db_session.in_transaction()
    finally:
        app.dependency_overrides.clear()

    # Direct repository calls cannot bypass lifecycle policy either
    with pytest.raises(HistoricalComparisonLockedError):
        await repo.soft_delete(done_id)
    assert not db_session.in_transaction()

    with pytest.raises(ComparisonProcessingLockedError):
        await repo.soft_delete(proc_id)
    assert not db_session.in_transaction()

    entity_done = await repo.get_active_by_id(done_id)
    assert entity_done is not None
    entity_done.name = "Unauthorized Rename"
    with pytest.raises(HistoricalComparisonLockedError):
        await repo.update(entity_done)
    assert not db_session.in_transaction()

    # Verify zero DB mutation and zero logs created
    db_session.expire_all()
    persisted_done = (await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == done_id))).scalar_one()
    persisted_proc = (await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == proc_id))).scalar_one()
    assert persisted_done.is_deleted is False
    assert persisted_done.name != "Unauthorized Rename"
    assert persisted_proc.is_deleted is False
    assert (
        await db_session.execute(
            select(func.count(ComparisonLogModel.id)).where(
                ComparisonLogModel.comparison_id.in_([done_id, proc_id])
            )
        )
    ).scalar_one() == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("status_val", [ComparisonStatusEnum.BORRADOR.value, ComparisonStatusEnum.ERROR.value])
async def test_soft_delete_succeeds_for_borrador_and_error(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status_val: str,
):
    monkeypatch.chdir(tmp_path)
    comp, _ = await _seed_isolated_comparison(db_session, tmp_path, status=status_val)
    comp_id = comp.id

    repo = ComparisonRepositoryImpl(db_session)
    app.dependency_overrides[get_delete_comparison_use_case] = lambda: DeleteComparisonUseCase(repo)
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.delete(f"/api/v1/comparisons/{comp_id}")
            assert resp.status_code == 204
    finally:
        app.dependency_overrides.clear()

    db_session.expire_all()
    persisted = (await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp_id))).scalar_one()
    assert persisted.is_deleted is True
    assert persisted.deleted_at is not None


@pytest.mark.asyncio
async def test_concurrent_soft_delete_vs_calculation_and_upload_blocked(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    comp, _ = await _seed_isolated_comparison(db_session, tmp_path, status=ComparisonStatusEnum.BORRADOR.value)
    del_use_case = DeleteComparisonUseCase(ComparisonRepositoryImpl(db_session))

    with comparison_execution_locks.acquire(comp.id, operation="recalculation"):
        with pytest.raises(ComparisonProcessingLockedError) as exc_calc:
            await del_use_case.execute(comp.id)
        assert exc_calc.value.error_code == "COMPARISON_PROCESSING_LOCKED"

    with comparison_execution_locks.acquire(comp.id, operation="file_upload"):
        with pytest.raises(ComparisonProcessingLockedError) as exc_up:
            await del_use_case.execute(comp.id)
        assert exc_up.value.error_code == "COMPARISON_PROCESSING_LOCKED"

    persisted = (await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == comp.id))).scalar_one()
    assert persisted.is_deleted is False


# ---------------------------------------------------------------------------
# F. M-01 — Post-Commit Refresh Failure Preserves Committed File & DB State
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_m01_post_commit_refresh_failure_preserves_committed_file_and_metadata(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    comp, local_paths = await _seed_isolated_comparison(
        db_session, tmp_path, status=ComparisonStatusEnum.BORRADOR.value
    )
    comp_id = comp.id
    target_path = local_paths["BACKUP_JD"]

    new_bytes = b"PK\x03\x04NEW_COMMITTED_PAYLOAD_V2"
    expected_sha = _sha256_bytes(new_bytes)
    staging_path = tmp_path / "stage_m01.xlsx"
    staging_path.write_bytes(new_bytes)

    async def _fail_refresh(instance, *args, **kwargs):
        raise RuntimeError("Simulated transient DB failure during post-commit refresh")

    monkeypatch.setattr(db_session, "refresh", _fail_refresh)

    use_case = UploadComparisonFileUseCase(db_session)
    dto = await use_case.execute(
        comparison_id=comp_id,
        file_type="BACKUP_JD",
        file_name=Path(BACKUP_ABRIL).name,
        file_path=os.path.join("uploaded_files", str(comp_id), target_path.name),
        file_size=len(new_bytes),
        staging_file_path=str(staging_path),
    )

    assert dto.file_size == len(new_bytes)
    assert target_path.exists()
    assert target_path.read_bytes() == new_bytes
    # No leftover backup or temp files
    comp_dir = tmp_path / "uploaded_files" / str(comp_id)
    assert not [p.name for p in comp_dir.iterdir() if p.name.startswith(".teleco_")]

    persisted_file = (
        await db_session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comp_id,
                UploadedFileModel.file_type == "BACKUP_JD",
            )
        )
    ).scalar_one()
    assert persisted_file.checksum == expected_sha
    assert persisted_file.file_size == len(new_bytes)


# ---------------------------------------------------------------------------
# G. M-02 — Explicit Session Rollback Keeps Direct Caller Sessions Clean
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_m02_rejections_roll_back_session_cleanly_for_reuse(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    comp_locked, _ = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.COMPLETADA.value,
        results={"SERVICIO DE DATOS": {"status": "PASS", "resultado_final": 100.0}},
    )
    comp_missing, _ = await _seed_isolated_comparison(
        db_session,
        tmp_path,
        status=ComparisonStatusEnum.BORRADOR.value,
        attach_backup=False,
    )
    # Close any transaction opened by setup fixture before exercising rejections
    locked_id = comp_locked.id
    missing_id = comp_missing.id
    await db_session.commit()
    assert not db_session.in_transaction()

    calc_uc = CalculateComparisonUseCase(db_session)
    with pytest.raises(HistoricalComparisonLockedError):
        await calc_uc.execute(locked_id)
    assert not db_session.in_transaction()

    with pytest.raises(ValueError, match="Faltan archivos requeridos"):
        await calc_uc.execute(missing_id)
    assert not db_session.in_transaction()

    up_uc = UploadComparisonFileUseCase(db_session)
    with pytest.raises(HistoricalComparisonLockedError):
        await up_uc.execute(locked_id, "BACKUP_JD", "x.xlsx", "uploaded_files/x.xlsx", 10)
    assert not db_session.in_transaction()

    snap_uc = CreateInventorySnapshotUseCase(db_session)
    with pytest.raises(HistoricalComparisonLockedError):
        await snap_uc.execute(CreateInventorySnapshotDTO(comparison_id=locked_id, snapshot_name="Rejected"))
    assert not db_session.in_transaction()

    # Session remains usable for subsequent legitimate operations
    row = (await db_session.execute(select(ComparisonModel).where(ComparisonModel.id == missing_id))).scalar_one()
    assert row.status == ComparisonStatusEnum.BORRADOR.value


# ---------------------------------------------------------------------------
# H. L-01 & L-02 — Mid-Copy Fault Injection & End-to-End Checksum Consistency
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_l01_mid_copy_failure_restores_original_bytes_without_orphans(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    comp, local_paths = await _seed_isolated_comparison(
        db_session, tmp_path, status=ComparisonStatusEnum.BORRADOR.value
    )
    comp_id = comp.id
    target_path = local_paths["BACKUP_JD"]
    original_bytes = target_path.read_bytes()
    original_sha = _sha256_bytes(original_bytes)

    staging_file = tmp_path / "stage_l01.xlsx"
    staging_file.write_bytes(b"NEW_DATA_PARTIAL_FAIL")

    def _partial_copy_boom(src, dst, *args, **kwargs):
        with open(dst, "wb") as f:
            f.write(b"CORRUPTED_PARTIAL_WRITE")
        raise OSError("Simulated disk write failure mid-copy")

    monkeypatch.setattr(shutil, "copyfile", _partial_copy_boom)

    use_case = UploadComparisonFileUseCase(db_session)
    with pytest.raises(OSError, match="Simulated disk write failure"):
        await use_case.execute(
            comparison_id=comp_id,
            file_type="BACKUP_JD",
            file_name=Path(BACKUP_ABRIL).name,
            file_path=os.path.join("uploaded_files", str(comp_id), target_path.name),
            file_size=21,
            staging_file_path=str(staging_file),
        )

    assert not db_session.in_transaction()
    assert target_path.read_bytes() == original_bytes
    comp_dir = tmp_path / "uploaded_files" / str(comp_id)
    assert not [p.name for p in comp_dir.iterdir() if p.name.startswith(".teleco_")]

    db_file = (
        await db_session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comp_id,
                UploadedFileModel.file_type == "BACKUP_JD",
            )
        )
    ).scalar_one()
    assert db_file.checksum == original_sha


@pytest.mark.asyncio
async def test_l02_checksum_updated_on_replacement_preserved_on_failure_and_used_in_snapshot(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.chdir(tmp_path)
    comp, local_paths = await _seed_isolated_comparison(
        db_session, tmp_path, status=ComparisonStatusEnum.BORRADOR.value, attach_backup=False
    )
    comp_id = comp.id
    use_case = UploadComparisonFileUseCase(db_session)

    # 1. Initial upload records exact SHA-256 of BACKUP_ABRIL
    backup_v1_bytes = Path(BACKUP_ABRIL).read_bytes()
    sha_v1 = _sha256_bytes(backup_v1_bytes)
    assert sha_v1 == _sha256_bytes(backup_v1_bytes)  # deterministic

    stage_v1 = tmp_path / "stage_v1.xlsx"
    stage_v1.write_bytes(backup_v1_bytes)
    dest_rel = os.path.join("uploaded_files", str(comp_id), "BACKUP_JD_BackUp.xlsx")
    await use_case.execute(
        comparison_id=comp_id,
        file_type="BACKUP_JD",
        file_name="BackUp.xlsx",
        file_path=dest_rel,
        file_size=len(backup_v1_bytes),
        staging_file_path=str(stage_v1),
    )

    row_v1 = (
        await db_session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comp_id,
                UploadedFileModel.file_type == "BACKUP_JD",
            )
        )
    ).scalar_one()
    assert row_v1.checksum == sha_v1

    # 2. Failed same-filename replacement preserves v1 checksum & bytes
    stage_bad = tmp_path / "stage_bad.xlsx"
    stage_bad.write_bytes(b"TAMPERED_FAIL")
    real_commit = db_session.commit

    async def _fail_once_commit():
        raise RuntimeError("Simulated commit failure L02")

    monkeypatch.setattr(db_session, "commit", _fail_once_commit)
    with pytest.raises(RuntimeError, match="Simulated commit failure L02"):
        await use_case.execute(
            comparison_id=comp_id,
            file_type="BACKUP_JD",
            file_name="BackUp.xlsx",
            file_path=dest_rel,
            file_size=13,
            staging_file_path=str(stage_bad),
        )
    monkeypatch.setattr(db_session, "commit", real_commit)
    db_session.expire_all()
    row_after_fail = (
        await db_session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comp_id,
                UploadedFileModel.file_type == "BACKUP_JD",
            )
        )
    ).scalar_one()
    assert row_after_fail.checksum == sha_v1
    assert (tmp_path / dest_rel).read_bytes() == backup_v1_bytes

    # 3. Valid same-filename replacement with modified workbook bytes (valid xlsx with extra ZIP comment/appended byte -> valid openpyxl loadable)
    # Use a real copy of CLARO_ABRIL (valid .xlsx) or BACKUP_ABRIL; let's modify ZIP comment cleanly in memory so openpyxl parses it AND SHA-256 differs!
    import zipfile, io
    buf = io.BytesIO(backup_v1_bytes)
    with zipfile.ZipFile(buf, "a") as zf:
        zf.comment = b"teleco-l02-checksum-change"
    backup_v2_bytes = buf.getvalue()
    sha_v2 = _sha256_bytes(backup_v2_bytes)
    assert sha_v2 != sha_v1

    stage_v2 = tmp_path / "stage_v2.xlsx"
    stage_v2.write_bytes(backup_v2_bytes)
    await use_case.execute(
        comparison_id=comp_id,
        file_type="BACKUP_JD",
        file_name="BackUp.xlsx",
        file_path=dest_rel,
        file_size=len(backup_v2_bytes),
        staging_file_path=str(stage_v2),
    )

    row_v2 = (
        await db_session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comp_id,
                UploadedFileModel.file_type == "BACKUP_JD",
            )
        )
    ).scalar_one()
    assert row_v2.checksum == sha_v2
    assert compute_file_sha256(str(tmp_path / dest_rel)) == sha_v2

    # 4. Calculation snapshot uses updated SHA-256 v2 (not stale v1)
    calc_dto = await CalculateComparisonUseCase(db_session).execute(comp_id)
    backup_snap = next(f for f in calc_dto.results["_snapshot"]["files_snapshot"] if f["file_type"] == "BACKUP_JD")
    assert backup_snap["sha256_checksum"] == sha_v2

