"""
DeleteTelecomLineUseCase — Soft delete de un activo del inventario.
"""
import logging
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.telecom_line_model import TelecomLineModel

logger = logging.getLogger(__name__)


class DeleteTelecomLineUseCase:
    """Caso de uso para dar de baja lógica a una línea (Soft Delete)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, line_id: UUID) -> bool:
        logger.info(f"DeleteTelecomLineUseCase | Soft deleting line_id={line_id}")

        # 1. Recuperar activo
        result = await self.session.execute(
            select(TelecomLineModel).where(
                TelecomLineModel.asset_id == line_id,
                TelecomLineModel.is_deleted.is_(False)
            )
        )
        line = result.scalar_one_or_none()
        if not line:
            logger.warning(f"DeleteTelecomLineUseCase | Line not found or already deleted | ID={line_id}")
            return False

        # 2. Marcar como eliminado y actualizar estado
        line.is_deleted = True
        line.status = "INACTIVO"

        await self.session.commit()
        logger.info(f"DeleteTelecomLineUseCase | Soft deleted successfully | ID={line_id}")
        return True
