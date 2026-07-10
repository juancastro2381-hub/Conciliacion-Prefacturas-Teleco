"""
ComparisonRepository — Contrato de repositorio para la entidad Comparison.
Extiende BaseRepository con operaciones específicas de comparaciones.
"""
from abc import abstractmethod
from typing import Optional
from uuid import UUID

from src.domain.entities.comparison import Comparison
from src.domain.repositories.base_repository import BaseRepository


class ComparisonRepository(BaseRepository[Comparison, UUID]):
    """
    Repositorio de comparaciones.
    Todas las queries activas filtran is_deleted = FALSE automáticamente.
    """

    @abstractmethod
    async def get_active_by_id(self, id: UUID) -> Optional[Comparison]:
        """
        Obtiene una comparación activa (no eliminada) por su ID.
        Retorna None si no existe o si está marcada como eliminada.
        """
        ...

    @abstractmethod
    async def list_active(
        self, skip: int = 0, limit: int = 100
    ) -> tuple[list[Comparison], int]:
        """
        Lista comparaciones activas con paginación.
        Retorna (items, total_count).
        Ordena por created_at DESC.
        """
        ...

    @abstractmethod
    async def soft_delete(self, id: UUID) -> bool:
        """
        Realiza soft delete: marca is_deleted=TRUE y deleted_at=now().
        Retorna True si se eliminó, False si no existía o ya estaba eliminada.
        """
        ...
