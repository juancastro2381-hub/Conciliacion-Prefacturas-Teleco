"""
AnnualTariffConfigRepositoryImpl — Implementación concreta de SQLAlchemy del repositorio de tarifas anuales.
"""
import logging
from typing import Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.domain.entities.annual_tariff_config import AnnualTariffConfig
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.repositories.annual_tariff_config_repository import AnnualTariffConfigRepository
from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel

logger = logging.getLogger(__name__)

class AnnualTariffConfigRepositoryImpl(AnnualTariffConfigRepository):
    """Implementación de SQLAlchemy 2.x para AnnualTariffConfigRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, entity: AnnualTariffConfig) -> AnnualTariffConfig:
        model = self._to_model(entity)
        self.session.add(model)
        await self.session.commit()
        await self.session.refresh(model)
        logger.debug(f"AnnualTariffConfigRepo | created id={model.id}")
        return self._to_entity(model)

    async def get_by_id(self, id: UUID) -> Optional[AnnualTariffConfig]:
        result = await self.session.execute(
            select(AnnualTariffConfigModel).where(AnnualTariffConfigModel.id == id)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_all(self, skip: int = 0, limit: int = 100) -> list[AnnualTariffConfig]:
        result = await self.session.execute(
            select(AnnualTariffConfigModel)
            .order_by(AnnualTariffConfigModel.year.desc())
            .offset(skip)
            .limit(limit)
        )
        return [self._to_entity(m) for m in result.scalars().all()]

    async def update(self, entity: AnnualTariffConfig) -> AnnualTariffConfig:
        result = await self.session.execute(
            select(AnnualTariffConfigModel).where(AnnualTariffConfigModel.id == entity.id)
        )
        model = result.scalar_one_or_none()
        if not model:
            raise ValueError(f"No se encontró la configuración con id {entity.id}")
        
        model.provider = entity.provider.value if isinstance(entity.provider, ProviderEnum) else entity.provider
        model.year = entity.year
        model.annual_adjustment_rate = entity.annual_adjustment_rate
        model.effective_from = entity.effective_from
        model.description = entity.description
        
        await self.session.commit()
        await self.session.refresh(model)
        logger.debug(f"AnnualTariffConfigRepo | updated id={model.id}")
        return self._to_entity(model)

    async def delete(self, id: UUID) -> bool:
        result = await self.session.execute(
            select(AnnualTariffConfigModel).where(AnnualTariffConfigModel.id == id)
        )
        model = result.scalar_one_or_none()
        if not model:
            return False
        
        await self.session.delete(model)
        await self.session.commit()
        logger.debug(f"AnnualTariffConfigRepo | deleted id={id}")
        return True

    async def get_by_provider_and_year(self, provider: ProviderEnum, year: int) -> Optional[AnnualTariffConfig]:
        result = await self.session.execute(
            select(AnnualTariffConfigModel)
            .where(
                AnnualTariffConfigModel.provider == provider.value,
                AnnualTariffConfigModel.year == year
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    # Helper mapping methods
    def _to_model(self, entity: AnnualTariffConfig) -> AnnualTariffConfigModel:
        return AnnualTariffConfigModel(
            id=entity.id,
            provider=entity.provider.value if isinstance(entity.provider, ProviderEnum) else entity.provider,
            year=entity.year,
            annual_adjustment_rate=entity.annual_adjustment_rate,
            effective_from=entity.effective_from,
            description=entity.description,
            created_at=entity.created_at,
            updated_at=entity.updated_at
        )

    def _to_entity(self, model: AnnualTariffConfigModel) -> AnnualTariffConfig:
        return AnnualTariffConfig(
            id=model.id,
            provider=ProviderEnum(model.provider),
            year=model.year,
            annual_adjustment_rate=model.annual_adjustment_rate,
            effective_from=model.effective_from,
            description=model.description,
            created_at=model.created_at,
            updated_at=model.updated_at
        )
