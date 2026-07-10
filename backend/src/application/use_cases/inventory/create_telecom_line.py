"""
CreateTelecomLineUseCase — Registrar nueva línea en el inventario activo.
"""
import logging
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.telecom_line_model import TelecomLineModel
from src.presentation.schemas.telecom_line_schema import TelecomLineCreate

logger = logging.getLogger(__name__)


class CreateTelecomLineUseCase:
    """Caso de uso para registrar una nueva línea."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, tenant_id: UUID, schema: TelecomLineCreate) -> TelecomLineModel:
        logger.info(f"CreateTelecomLineUseCase | Registering service_id={schema.service_id!r}")

        # 1. Validar duplicados en inventario activo
        existing_res = await self.session.execute(
            select(TelecomLineModel).where(
                TelecomLineModel.service_id == schema.service_id,
                TelecomLineModel.is_deleted.is_(False)
            )
        )
        if existing_res.scalar_one_or_none():
            raise ValueError(f"El ID de servicio '{schema.service_id}' ya está registrado en el inventario activo.")

        # 2. Instanciar TelecomLine (Joined Table Inheritance)
        new_line = TelecomLineModel(
            tenant_id=tenant_id,
            site_id=schema.site_id,
            cost_center_id=schema.cost_center_id,
            technology_id=schema.technology_id,
            status="ACTIVO",
            service_id=schema.service_id,
            provider=schema.provider.value,
            monthly_cost=schema.monthly_cost
        )
        self.session.add(new_line)
        await self.session.commit()
        await self.session.refresh(new_line)

        logger.info(f"CreateTelecomLineUseCase | Registered successfully | ID={new_line.id}")
        return new_line
