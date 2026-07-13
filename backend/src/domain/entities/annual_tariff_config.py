"""
AnnualTariffConfig — Entidad pura del dominio para vigencia tarifaria anual.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional
from uuid import UUID, uuid4
from src.domain.enums.provider_enum import ProviderEnum

@dataclass
class AnnualTariffConfig:
    """Entidad de dominio: Configuración anual de vigencia tarifaria."""

    provider: ProviderEnum
    year: int
    annual_adjustment_rate: float # ej: 0.1015 (10.15%)
    effective_from: date
    description: Optional[str] = None
    
    id: UUID = field(default_factory=uuid4)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
