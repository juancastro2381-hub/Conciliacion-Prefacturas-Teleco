"""
UploadComparisonFileUseCase — Registrar y guardar un archivo prefactura o backup para una comparación.
"""
import logging
import os
import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.audit_encoding import prepare_audit_message
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
from src.domain.services.calculation_snapshot import compute_file_sha256
from src.domain.services.document_validation import (
    DocumentValidationError,
    DocumentValidationService,
)
from src.infrastructure.config.settings import settings
from src.domain.services.comparison_lifecycle_policy import (
    ComparisonLifecyclePolicy,
    comparison_execution_locks,
    lock_and_load_active_comparison,
    rollback_if_in_transaction,
)
from src.application.dtos.uploaded_file_dto import UploadedFileDTO

logger = logging.getLogger(__name__)


class UploadComparisonFileUseCase:
    """Caso de uso para registrar la carga de un archivo prefactura o backup."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(
        self,
        comparison_id: UUID,
        file_type: str,
        file_name: str,
        file_path: str,
        file_size: int,
        staging_file_path: Optional[str] = None,
        mime_type: str = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        validate_document: bool = False,
    ) -> UploadedFileDTO:
        logger.info(f"UploadComparisonFileUseCase | comparison_id={comparison_id} | type={file_type} | file={file_name}")

        with comparison_execution_locks.acquire(comparison_id, operation="file_upload"):
            # 1. Bloquear fila y verificar que la comparación exista y sea mutable
            comp = await lock_and_load_active_comparison(
                self.session, comparison_id, operation="file_upload"
            )
            if not comp:
                await rollback_if_in_transaction(self.session)
                raise ValueError(f"Comparación {comparison_id} no encontrada o fue eliminada.")

            try:
                ComparisonLifecyclePolicy.assert_can_mutate_files(
                    comparison_id=comparison_id,
                    status_val=comp.status,
                    operation="file_upload",
                )
            except Exception:
                await rollback_if_in_transaction(self.session)
                raise

            expected_provider = comp.provider
            expected_month_prev = comp.month_previous
            expected_month_curr = comp.month_current

            source_for_check = staging_file_path or (file_path if file_path and os.path.exists(file_path) else None)
            precomputed_checksum = compute_file_sha256(source_for_check) if source_for_check else None

            if precomputed_checksum:
                dup_res = await self.session.execute(
                    select(UploadedFileModel).where(
                        UploadedFileModel.comparison_id == comparison_id,
                        UploadedFileModel.file_type != file_type,
                        UploadedFileModel.checksum == precomputed_checksum,
                    )
                )
                duplicate_file = dup_res.scalar_one_or_none()
                if duplicate_file is not None:
                    conflicting_type = duplicate_file.file_type
                    conflicting_name = duplicate_file.file_name
                    await rollback_if_in_transaction(self.session)
                    raise DocumentValidationError(
                        "DUPLICATE_FILE_CONTENT",
                        f"El archivo '{file_name}' es idéntico (SHA-256) al ya cargado en '{conflicting_type}'. "
                        "Cada espacio requiere un documento distinto.",
                        details={
                            "file_type": file_type,
                            "conflicting_file_type": conflicting_type,
                            "conflicting_file_name": conflicting_name,
                            "checksum": precomputed_checksum,
                        },
                    )

            if validate_document and source_for_check:
                try:
                    DocumentValidationService.validate_upload(
                        file_path=source_for_check,
                        file_type=file_type,
                        expected_provider=expected_provider,
                        month_previous=expected_month_prev,
                        month_current=expected_month_curr,
                        max_upload_bytes=settings.max_upload_size_bytes,
                        max_uncompressed_bytes=settings.max_xlsx_uncompressed_bytes,
                    )
                except DocumentValidationError:
                    await rollback_if_in_transaction(self.session)
                    raise

            temp_dest_path: Optional[str] = None
            backup_path: Optional[str] = None
            replaced_target = False
            committed = False
            old_path: Optional[str] = None
            upload_timestamp = datetime.now(timezone.utc)

            # ----------------- FASE PRE-COMMIT ----------------- #
            try:
                # 2. Preparar archivo en el mismo filesystem antes de tocar file_path
                if staging_file_path:
                    dest_dir = os.path.dirname(file_path) or "."
                    os.makedirs(dest_dir, exist_ok=True)
                    tmp_fd, temp_dest_path = tempfile.mkstemp(
                        dir=dest_dir, prefix=".teleco_tmp_", suffix=".xlsx"
                    )
                    os.close(tmp_fd)
                    shutil.copyfile(staging_file_path, temp_dest_path)
                    new_checksum = compute_file_sha256(temp_dest_path)

                    if os.path.exists(file_path):
                        bak_fd, backup_path = tempfile.mkstemp(
                            dir=dest_dir, prefix=".teleco_bak_", suffix=".xlsx"
                        )
                        os.close(bak_fd)
                        shutil.copy2(file_path, backup_path)

                    os.replace(temp_dest_path, file_path)
                    temp_dest_path = None
                    replaced_target = True
                else:
                    new_checksum = (
                        compute_file_sha256(file_path)
                        if file_path and os.path.exists(file_path)
                        else None
                    )

                # 3. Buscar si ya existe un archivo de este tipo cargado para esta comparación
                existing_res = await self.session.execute(
                    select(UploadedFileModel).where(
                        UploadedFileModel.comparison_id == comparison_id,
                        UploadedFileModel.file_type == file_type
                    )
                )
                existing_file = existing_res.scalar_one_or_none()

                if existing_file:
                    old_path = existing_file.file_path
                    existing_file.file_name = file_name
                    existing_file.original_file_name = file_name
                    existing_file.file_path = file_path
                    existing_file.file_size = file_size
                    existing_file.mime_type = mime_type
                    existing_file.checksum = new_checksum
                    existing_file.storage_type = "LOCAL"
                    existing_file.uploaded_at = upload_timestamp

                    db_file = existing_file
                    logger.info(f"UploadComparisonFileUseCase | Overwriting existing file | ID={db_file.id}")
                else:
                    db_file = UploadedFileModel(
                        id=uuid.uuid4(),
                        comparison_id=comparison_id,
                        file_type=file_type,
                        file_name=file_name,
                        original_file_name=file_name,
                        file_path=file_path,
                        file_size=file_size,
                        mime_type=mime_type,
                        checksum=new_checksum,
                        storage_type="LOCAL",
                        uploaded_at=upload_timestamp,
                    )
                    self.session.add(db_file)
                    logger.info("UploadComparisonFileUseCase | Creating new file entry")

                await self.session.flush()

                # 4. Registrar log de auditoría
                audit_message = await prepare_audit_message(
                    self.session,
                    f"Archivo cargado exitosamente: {file_name} ({file_type})",
                )
                audit_log = ComparisonLogModel(
                    id=uuid.uuid4(),
                    comparison_id=comparison_id,
                    event_type=LogEventTypeEnum.FILE_UPLOADED,
                    severity=LogSeverityEnum.INFO,
                    message=audit_message,
                )
                self.session.add(audit_log)

                await self.session.commit()
                committed = True

                dto_snapshot = UploadedFileDTO(
                    id=db_file.id,
                    comparison_id=db_file.comparison_id,
                    file_type=db_file.file_type,
                    file_name=db_file.file_name,
                    original_file_name=db_file.original_file_name,
                    file_path=db_file.file_path,
                    file_size=db_file.file_size,
                    mime_type=db_file.mime_type,
                    storage_type=db_file.storage_type,
                    uploaded_at=db_file.uploaded_at or upload_timestamp,
                )
            except Exception:
                if not committed:
                    await rollback_if_in_transaction(self.session)
                    if temp_dest_path and os.path.exists(temp_dest_path):
                        try:
                            os.remove(temp_dest_path)
                        except Exception as tmp_err:
                            logger.warning(f"UploadComparisonFileUseCase | Failed to cleanup temp file {temp_dest_path}: {tmp_err}")
                    if replaced_target:
                        if backup_path and os.path.exists(backup_path):
                            try:
                                os.replace(backup_path, file_path)
                                backup_path = None
                            except Exception as restore_err:
                                logger.warning(f"UploadComparisonFileUseCase | Failed to restore backup {backup_path}: {restore_err}")
                        elif os.path.exists(file_path):
                            try:
                                os.remove(file_path)
                            except Exception as remove_err:
                                logger.warning(f"UploadComparisonFileUseCase | Failed to remove uncommitted file {file_path}: {remove_err}")
                    elif backup_path and os.path.exists(backup_path):
                        try:
                            os.remove(backup_path)
                        except Exception as bak_err:
                            logger.warning(f"UploadComparisonFileUseCase | Failed to cleanup unused backup {backup_path}: {bak_err}")
                raise

            # ----------------- FASE POST-COMMIT ----------------- #
            # DB ya fue confirmada: nunca ejecutar rollback ni revertir/borrar el archivo confirmado.
            if backup_path and os.path.exists(backup_path):
                try:
                    os.remove(backup_path)
                except Exception as cleanup_err:
                    logger.warning(f"UploadComparisonFileUseCase | Post-commit cleanup failed for backup {backup_path}: {cleanup_err}")

            if old_path and os.path.exists(old_path) and os.path.abspath(old_path) != os.path.abspath(file_path):
                try:
                    os.remove(old_path)
                except Exception as cleanup_err:
                    logger.warning(f"UploadComparisonFileUseCase | Post-commit cleanup failed for old file {old_path}: {cleanup_err}")

            try:
                await self.session.refresh(db_file)
                return UploadedFileDTO(
                    id=db_file.id,
                    comparison_id=db_file.comparison_id,
                    file_type=db_file.file_type,
                    file_name=db_file.file_name,
                    original_file_name=db_file.original_file_name,
                    file_path=db_file.file_path,
                    file_size=db_file.file_size,
                    mime_type=db_file.mime_type,
                    storage_type=db_file.storage_type,
                    uploaded_at=db_file.uploaded_at,
                )
            except Exception as refresh_err:
                logger.warning(
                    f"UploadComparisonFileUseCase | Post-commit refresh failed for file id={dto_snapshot.id} "
                    f"(DB commit and stored file remain intact): {refresh_err}"
                )
                return dto_snapshot
