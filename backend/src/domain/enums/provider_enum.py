"""
ProviderEnum — Proveedores válidos del sistema.
Solo estos 4 valores son aceptados en comparisons.provider.
"""
from enum import Enum


class ProviderEnum(str, Enum):
    """Proveedores de telecomunicaciones soportados."""

    CLARO_FIJO = "CLARO_FIJO"
    CW = "CW"
    MOVISTAR_FIJO = "MOVISTAR_FIJO"
    UFINET = "UFINET"
