"""
ListComparisonsUseCase — Caso de uso: Listar comparaciones activas paginadas.
Excluye registros con is_deleted = TRUE.
"""
import logging
import math

from src.application.dtos.comparison_dto import ComparisonDTO, PaginatedComparisonsDTO
from src.domain.repositories.comparison_repository import ComparisonRepository

logger = logging.getLogger(__name__)


class ListComparisonsUseCase:
    """Caso de uso: Listar comparaciones activas con paginación."""

    def __init__(self, repository: ComparisonRepository) -> None:
        self.repository = repository

    async def execute(
        self, page: int = 1, size: int = 20, include_results: bool = True
    ) -> PaginatedComparisonsDTO:
        page = max(1, page)
        size = min(max(1, size), 500)  # límite máximo de 500 por página
        skip = (page - 1) * size

        logger.info(f"ListComparisonsUseCase | page={page} size={size} include_results={include_results}")

        items, total = await self.repository.list_active(
            skip=skip, limit=size, include_results=include_results
        )
        pages = math.ceil(total / size) if total > 0 else 0

        dtos = [
            ComparisonDTO(
                id=e.id,
                name=e.name,
                provider=e.provider,
                month_previous=e.month_previous,
                month_current=e.month_current,
                status=e.status,
                version=e.version,
                is_deleted=e.is_deleted,
                deleted_at=e.deleted_at,
                completed_at=e.completed_at,
                execution_time_seconds=e.execution_time_seconds,
                created_at=e.created_at,
                updated_at=e.updated_at,
            )
            for e in items
        ]

        return PaginatedComparisonsDTO(
            items=dtos, total=total, page=page, size=size, pages=pages
        )
