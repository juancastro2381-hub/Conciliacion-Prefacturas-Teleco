"""
DTOs de Comparación — Capa de Aplicación.
Objetos de transferencia de datos entre capas.
Sin dependencias de ORM ni HTTP frameworks.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional
from uuid import UUID

from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum


@dataclass
class CreateComparisonDTO:
    """DTO de entrada para crear una nueva comparación."""

    name: str
    provider: ProviderEnum
    month_previous: date
    month_current: date


@dataclass
class ComparisonDTO:
    """DTO de salida que representa una comparación completa."""

    id: UUID
    name: str
    provider: ProviderEnum
    month_previous: date
    month_current: date
    status: ComparisonStatusEnum
    version: int
    is_deleted: bool
    deleted_at: Optional[datetime]
    completed_at: Optional[datetime]
    execution_time_seconds: Optional[int]
    created_at: datetime
    updated_at: datetime
    results: Optional[dict] = None
    uploaded_files: list = field(default_factory=list)



@dataclass
class PaginatedComparisonsDTO:
    """DTO paginado para listado de comparaciones."""

    items: list[ComparisonDTO]
    total: int
    page: int
    size: int
    pages: int
