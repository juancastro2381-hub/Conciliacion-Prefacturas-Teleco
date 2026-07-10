"""
LogSeverityEnum — Niveles de severidad para registros en comparison_logs.
Ajuste final v2: INFO / WARNING / ERROR.
"""
from enum import Enum


class LogSeverityEnum(str, Enum):
    """Nivel de severidad de un log de comparación."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
