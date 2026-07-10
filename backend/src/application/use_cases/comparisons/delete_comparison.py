"""
DeleteComparisonUseCase — Caso de uso: Soft delete de una comparación.
NO elimina físicamente. Marca is_deleted=TRUE y deleted_at=now().
"""
import logging
from uuid import UUID

from src.domain.repositories.comparison_repository import ComparisonRepository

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
        result = await self.repository.soft_delete(comparison_id)
        if result:
            logger.info(f"DeleteComparisonUseCase | Soft deleted | id={comparison_id}")
        else:
            logger.warning(f"DeleteComparisonUseCase | Not found or already deleted | id={comparison_id}")
        return result
