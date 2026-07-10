"""
ComparisonLog — Entidad pura del dominio.
Registra eventos de auditoría de una comparación.
Tabla activa desde Fase 1, usada intensivamente en Fase 6+.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum


@dataclass
class ComparisonLog:
    """Entidad de dominio: Registro de eventos de una comparación."""

    comparison_id: UUID
    event_type: LogEventTypeEnum
    message: str

    # Identidad
    id: UUID = field(default_factory=uuid4)

    # Severidad (Ajuste v2)
    severity: LogSeverityEnum = LogSeverityEnum.INFO

    # Auditoría
    created_at: Optional[datetime] = None
