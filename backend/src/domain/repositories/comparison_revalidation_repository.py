"""
ComparisonRevalidationRepository — Contrato abstracto append-only para revalidaciones históricas (Fase 8B).
Prohíbe terminantemente UPDATE y DELETE para garantizar la inmutabilidad histórica.
"""
from abc import ABC, abstractmethod
from typing import List, Optional
import uuid

from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel


class ComparisonRevalidationRepository(ABC):
    """
    Repositorio append-only para comparison_revalidations.
    Exclusivamente operaciones de creación (INSERT) y lectura (SELECT).
    """

    @abstractmethod
    async def create(
        self, revalidation: ComparisonRevalidationModel
    ) -> ComparisonRevalidationModel:
        """Persiste una nueva revalidación histórica de forma append-only."""
        ...

    @abstractmethod
    async def get_by_id(
        self, revalidation_id: uuid.UUID
    ) -> Optional[ComparisonRevalidationModel]:
        """Obtiene una revalidación por su identificador único."""
        ...

    @abstractmethod
    async def list_by_comparison_id(
        self, comparison_id: uuid.UUID
    ) -> List[ComparisonRevalidationModel]:
        """Lista todas las revalidaciones históricas de una comparación ordenadas por revalidation_number."""
        ...

    @abstractmethod
    async def get_latest_by_comparison_id(
        self, comparison_id: uuid.UUID
    ) -> Optional[ComparisonRevalidationModel]:
        """Obtiene la revalidación más reciente para una comparación."""
        ...

    @abstractmethod
    async def update(self, *args, **kwargs) -> None:
        """Prohibido por gobernanza append-only. Lanza ImmutableRevalidationRecordError."""
        ...

    @abstractmethod
    async def delete(self, *args, **kwargs) -> None:
        """Prohibido por gobernanza append-only. Lanza ImmutableRevalidationRecordError."""
        ...
