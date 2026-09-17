"""
ComparisonRevalidationRepositoryImpl — Implementación concreta append-only para comparison_revalidations.
Prohíbe terminantemente modificaciones (UPDATE) y eliminaciones (DELETE) para preservar la inmutabilidad histórica.
"""
import logging
from uuid import UUID
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.exceptions.revalidation_exceptions import ImmutableRevalidationRecordError
from src.domain.repositories.comparison_revalidation_repository import (
    ComparisonRevalidationRepository,
)
from src.infrastructure.database.models.comparison_revalidation_model import (
    ComparisonRevalidationModel,
)

logger = logging.getLogger(__name__)


class ComparisonRevalidationRepositoryImpl(ComparisonRevalidationRepository):
    """Implementación SQLAlchemy 2.x estrictamente append-only del repositorio de revalidaciones."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self, revalidation: ComparisonRevalidationModel
    ) -> ComparisonRevalidationModel:
        """Persiste un nuevo registro de revalidación histórica de forma append-only."""
        self.session.add(revalidation)
        await self.session.flush()
        logger.debug(
            f"ComparisonRevalidationRepo | Created revalidation id={revalidation.id} "
            f"for comparison_id={revalidation.comparison_id}, rev_num={revalidation.revalidation_number}"
        )
        return revalidation

    async def get_by_id(
        self, revalidation_id: UUID
    ) -> Optional[ComparisonRevalidationModel]:
        """Obtiene una revalidación por su identificador único primario."""
        result = await self.session.execute(
            select(ComparisonRevalidationModel).where(
                ComparisonRevalidationModel.id == revalidation_id
            )
        )
        return result.scalar_one_or_none()

    async def list_by_comparison_id(
        self, comparison_id: UUID
    ) -> List[ComparisonRevalidationModel]:
        """Lista todas las revalidaciones históricas de una comparación ordenadas ascendentemente."""
        result = await self.session.execute(
            select(ComparisonRevalidationModel)
            .where(ComparisonRevalidationModel.comparison_id == comparison_id)
            .order_by(ComparisonRevalidationModel.revalidation_number.asc())
        )
        return list(result.scalars().all())

    async def get_latest_by_comparison_id(
        self, comparison_id: UUID
    ) -> Optional[ComparisonRevalidationModel]:
        """Obtiene la revalidación más reciente para una comparación dada."""
        result = await self.session.execute(
            select(ComparisonRevalidationModel)
            .where(ComparisonRevalidationModel.comparison_id == comparison_id)
            .order_by(ComparisonRevalidationModel.revalidation_number.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def update(self, *args, **kwargs) -> None:
        """Prohibido por gobernanza append-only."""
        raise ImmutableRevalidationRecordError(
            "Gobernanza append-only violada: Modificar (UPDATE) registros en comparison_revalidations está estrictamente prohibido."
        )

    async def delete(self, *args, **kwargs) -> None:
        """Prohibido por gobernanza append-only."""
        raise ImmutableRevalidationRecordError(
            "Gobernanza append-only violada: Eliminar (DELETE) registros en comparison_revalidations está estrictamente prohibido."
        )
