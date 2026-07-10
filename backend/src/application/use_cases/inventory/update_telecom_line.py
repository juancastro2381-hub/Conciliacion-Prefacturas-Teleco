"""
UpdateTelecomLineUseCase — Actualizar una línea de telecomunicaciones activa.
"""
import logging
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.telecom_line_model import TelecomLineModel
from src.presentation.schemas.telecom_line_schema import TelecomLineUpdate

logger = logging.getLogger(__name__)


class UpdateTelecomLineUseCase:
    """Caso de uso para modificar propiedades de una línea."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, line_id: UUID, schema: TelecomLineUpdate) -> TelecomLineModel | None:
        logger.info(f"UpdateTelecomLineUseCase | Updating line_id={line_id}")

        # 1. Recuperar activo
        result = await self.session.execute(
            select(TelecomLineModel).where(
                TelecomLineModel.asset_id == line_id,
                TelecomLineModel.is_deleted.is_(False)
            )
        )
        line = result.scalar_one_or_none()
        if not line:
            return None

        # 2. Modificar propiedades provistas
        if schema.provider is not None:
            line.provider = schema.provider.value
        if schema.monthly_cost is not None:
            line.monthly_cost = schema.monthly_cost
        if schema.site_id is not None:
            line.site_id = schema.site_id
        if schema.cost_center_id is not None:
            line.cost_center_id = schema.cost_center_id
        if schema.technology_id is not None:
            line.technology_id = schema.technology_id
        if schema.status is not None:
            line.status = schema.status

        # 3. Guardar cambios
        await self.session.commit()
        await self.session.refresh(line)

        logger.info(f"UpdateTelecomLineUseCase | Line updated successfully | ID={line.id}")
        return line
