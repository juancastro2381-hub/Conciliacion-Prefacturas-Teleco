"""
LogEventTypeEnum — Tipos de eventos registrables en comparison_logs.
Esta tabla es utilizada desde Fase 1 y crece en fases posteriores.
"""
from enum import Enum


class LogEventTypeEnum(str, Enum):
    """Tipos de eventos de auditoría de una comparación."""

    COMPARISON_CREATED = "COMPARISON_CREATED"
    FILE_UPLOADED = "FILE_UPLOADED"
    COMPARISON_EXECUTED = "COMPARISON_EXECUTED"
    EXPORT_GENERATED = "EXPORT_GENERATED"
    ERROR = "ERROR"
