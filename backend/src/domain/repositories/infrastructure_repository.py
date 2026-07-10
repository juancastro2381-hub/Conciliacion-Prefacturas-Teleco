"""
InfrastructureRepository — Contrato de repositorio para el catálogo de infraestructuras.
Catálogo fijo de 8 registros. Solo lectura en operación normal.
"""
from abc import abstractmethod
from typing import Optional

from src.domain.entities.infrastructure import Infrastructure
from src.domain.repositories.base_repository import BaseRepository


class InfrastructureRepository(BaseRepository[Infrastructure, int]):
    """
    Repositorio de tipos de infraestructura (catálogo fijo).
    IDs son SMALLINT fijos (1-8).
    """

    @abstractmethod
    async def get_by_code(self, code: str) -> Optional[Infrastructure]:
        """Obtiene una infraestructura por su código único (ej: 'DATOS', 'FIBRA_OPTICA')."""
        ...

    @abstractmethod
    async def list_all(self, skip: int = 0, limit: int = 100) -> list[Infrastructure]:
        """Lista todas las infraestructuras del catálogo, ordenadas por ID."""
        ...
