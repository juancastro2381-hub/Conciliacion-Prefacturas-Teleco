"""
UploadComparisonFileUseCase — Registrar y guardar un archivo prefactura o backup para una comparación.
"""
import logging
import os
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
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
    ) -> UploadedFileDTO:
        logger.info(f"UploadComparisonFileUseCase | comparison_id={comparison_id} | type={file_type} | file={file_name}")

        # 1. Verificar que la comparación exista
        comp_res = await self.session.execute(
            select(ComparisonModel).where(
                ComparisonModel.id == comparison_id,
                ComparisonModel.is_deleted.is_(False)
            )
        )
        comp = comp_res.scalar_one_or_none()
        if not comp:
            raise ValueError(f"Comparación {comparison_id} no encontrada o fue eliminada.")

        # 2. Buscar si ya existe un archivo de este tipo cargado para esta comparación
        existing_res = await self.session.execute(
            select(UploadedFileModel).where(
                UploadedFileModel.comparison_id == comparison_id,
                UploadedFileModel.file_type == file_type
            )
        )
        existing_file = existing_res.scalar_one_or_none()

        if existing_file:
            # Eliminar archivo antiguo físicamente si existe
            old_path = existing_file.file_path
            if old_path and os.path.exists(old_path) and old_path != file_path:
                try:
                    os.remove(old_path)
                except Exception as cleanup_err:
                    logger.warning(f"UploadComparisonFileUseCase | Failed to delete old file {old_path}: {cleanup_err}")
            
            # Actualizar registro
            existing_file.file_name = file_name
            existing_file.original_file_name = file_name
            existing_file.file_path = file_path
            existing_file.file_size = file_size
            existing_file.storage_type = "LOCAL"
            
            db_file = existing_file
            logger.info(f"UploadComparisonFileUseCase | Overwriting existing file | ID={db_file.id}")
        else:
            # Crear nuevo registro
            db_file = UploadedFileModel(
                comparison_id=comparison_id,
                file_type=file_type,
                file_name=file_name,
                original_file_name=file_name,
                file_path=file_path,
                file_size=file_size,
                storage_type="LOCAL"
            )
            self.session.add(db_file)
            logger.info("UploadComparisonFileUseCase | Creating new file entry")

        await self.session.flush()

        # 3. Registrar log de auditoría
        audit_log = ComparisonLogModel(
            comparison_id=comparison_id,
            event_type=LogEventTypeEnum.FILE_UPLOADED,
            severity=LogSeverityEnum.INFO,
            message=f"Archivo cargado exitosamente: {file_name} ({file_type})"
        )
        self.session.add(audit_log)

        await self.session.commit()
        await self.session.refresh(db_file)

        return UploadedFileDTO(
            id=db_file.id,
            comparison_id=db_file.comparison_id,
            file_type=db_file.file_type,
            file_name=db_file.file_name,
            original_file_name=db_file.original_file_name,
            file_path=db_file.file_path,
            file_size=db_file.file_size,
            storage_type=db_file.storage_type,
            uploaded_at=db_file.uploaded_at
        )
