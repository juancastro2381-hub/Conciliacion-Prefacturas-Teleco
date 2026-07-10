"""
Comparison — Entidad pura del dominio.
Sin dependencias de ORM, Pydantic ni frameworks externos.
Representa el agregado raíz del sistema.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional
from uuid import UUID, uuid4

from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum


@dataclass
class Comparison:
    """Entidad de dominio: Comparación de prefacturas."""

    name: str
    provider: ProviderEnum
    month_previous: date
    month_current: date

    # Identidad
    id: UUID = field(default_factory=uuid4)

    # Estado
    status: ComparisonStatusEnum = ComparisonStatusEnum.BORRADOR
    version: int = 1  # Control de versión optimista (Ajuste v2)

    # Soft Delete (Corrección #5)
    is_deleted: bool = False
    deleted_at: Optional[datetime] = None

    # Métricas — utilizadas en Fase 6+ (Corrección #8)
    completed_at: Optional[datetime] = None
    execution_time_seconds: Optional[int] = None

    # Auditoría
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    # Relaciones y resultados (Single Source of Truth)
    results: Optional[dict] = None
    uploaded_files: list = field(default_factory=list)

