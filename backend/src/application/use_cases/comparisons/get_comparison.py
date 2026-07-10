"""
GetComparisonUseCase — Caso de uso: Obtener comparación por ID.
Solo retorna comparaciones activas (no eliminadas).
"""
import logging
from uuid import UUID

from src.application.dtos.comparison_dto import ComparisonDTO
from src.domain.repositories.comparison_repository import ComparisonRepository

logger = logging.getLogger(__name__)


class GetComparisonUseCase:
    """Caso de uso: Obtener una comparación activa por su ID."""

    def __init__(self, repository: ComparisonRepository) -> None:
        self.repository = repository

    async def execute(self, comparison_id: UUID) -> ComparisonDTO | None:
        logger.info(f"GetComparisonUseCase | id={comparison_id}")

        entity = await self.repository.get_active_by_id(comparison_id)
        if not entity:
            return None

        from src.application.dtos.uploaded_file_dto import UploadedFileDTO
        uploaded_files = [
            UploadedFileDTO(
                id=f.id,
                comparison_id=f.comparison_id,
                file_type=f.file_type,
                file_name=f.file_name,
                original_file_name=f.original_file_name,
                file_path=f.file_path,
                file_size=f.file_size,
                storage_type=f.storage_type.value,
                uploaded_at=f.uploaded_at,
            )
            for f in entity.uploaded_files
        ]

        return ComparisonDTO(
            id=entity.id,
            name=entity.name,
            provider=entity.provider,
            month_previous=entity.month_previous,
            month_current=entity.month_current,
            status=entity.status,
            version=entity.version,
            is_deleted=entity.is_deleted,
            deleted_at=entity.deleted_at,
            completed_at=entity.completed_at,
            execution_time_seconds=entity.execution_time_seconds,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            results=entity.results,
            uploaded_files=uploaded_files,
        )

