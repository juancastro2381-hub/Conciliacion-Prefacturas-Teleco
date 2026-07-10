"""
GetTelecomLineUseCase — Obtener una línea activa por su ID.
"""
import logging
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.telecom_line_model import TelecomLineModel

logger = logging.getLogger(__name__)


class GetTelecomLineUseCase:
    """Caso de uso para consultar un activo de telecomunicación."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, line_id: UUID) -> TelecomLineModel | None:
        logger.info(f"GetTelecomLineUseCase | Querying line_id={line_id}")
        
        result = await self.session.execute(
            select(TelecomLineModel).where(
                TelecomLineModel.asset_id == line_id,
                TelecomLineModel.is_deleted.is_(False)
            )
        )
        return result.scalar_one_or_none()
