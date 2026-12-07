"""
DeleteComparisonUseCase — Caso de uso: Soft delete de una comparación.
NO elimina físicamente. Marca is_deleted=TRUE y deleted_at=now().
"""
import logging
from uuid import UUID

from src.domain.repositories.comparison_repository import ComparisonRepository
from src.domain.services.comparison_lifecycle_policy import (
    ComparisonLifecyclePolicy,
    comparison_execution_locks,
)

logger = logging.getLogger(__name__)


class DeleteComparisonUseCase:
    """
    Caso de uso: Eliminar (soft) una comparación por su ID.
    Retorna True si se eliminó, False si no existía o ya estaba eliminada.
    """

    def __init__(self, repository: ComparisonRepository) -> None:
        self.repository = repository

    async def execute(self, comparison_id: UUID) -> bool:
        logger.info(f"DeleteComparisonUseCase | id={comparison_id}")
        from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl

        if isinstance(self.repository, ComparisonRepositoryImpl):
            result = await self.repository.soft_delete(comparison_id)
        else:
            with comparison_execution_locks.acquire(comparison_id, operation="soft_delete"):
                existing = await self.repository.get_active_by_id(comparison_id)
                if not existing:
                    return False
                ComparisonLifecyclePolicy.assert_can_delete(comparison_id, existing.status)
                result = await self.repository.soft_delete(comparison_id)

        if result:
            logger.info(f"DeleteComparisonUseCase | Soft deleted | id={comparison_id}")
        else:
            logger.warning(f"DeleteComparisonUseCase | Not found or already deleted | id={comparison_id}")
        return result
