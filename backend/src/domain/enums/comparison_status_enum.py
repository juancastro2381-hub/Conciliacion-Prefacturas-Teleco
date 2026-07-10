"""
ComparisonStatusEnum — Estados oficiales del ciclo de vida de una comparación.
BORRADOR → PROCESANDO → COMPLETADA / ERROR
"""
from enum import Enum


class ComparisonStatusEnum(str, Enum):
    """Estado de una comparación de prefacturas."""

    BORRADOR = "BORRADOR"
    PROCESANDO = "PROCESANDO"
    COMPLETADA = "COMPLETADA"
    ERROR = "ERROR"
