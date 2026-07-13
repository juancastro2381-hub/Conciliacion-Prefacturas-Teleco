"""
AnnualTariffConfigRepository — Interfaz abstracta del repositorio de configuraciones de tarifas anuales.
"""
from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID
from src.domain.entities.annual_tariff_config import AnnualTariffConfig
from src.domain.repositories.base_repository import BaseRepository
from src.domain.enums.provider_enum import ProviderEnum

class AnnualTariffConfigRepository(BaseRepository[AnnualTariffConfig, UUID], ABC):
    """Interfaz del repositorio de configuraciones tarifarias anuales."""

    @abstractmethod
    async def get_by_provider_and_year(self, provider: ProviderEnum, year: int) -> Optional[AnnualTariffConfig]:
        """Obtiene la configuración tarifaria para un proveedor y año específicos."""
        ...
