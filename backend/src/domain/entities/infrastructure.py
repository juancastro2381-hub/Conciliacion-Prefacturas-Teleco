"""
Infrastructure — Entidad pura del dominio.
Catálogo fijo de tipos de infraestructura de telecomunicaciones.
IDs fijos SMALLINT (1-8). No UUID. (Corrección #2)
"""
from dataclasses import dataclass


@dataclass
class Infrastructure:
    """Entidad de dominio: Tipo de infraestructura de telecomunicaciones."""

    id: int   # SMALLINT, ID fijo del catálogo (1-8)
    code: str  # Código único: DATOS, INTERWAN, VIDEO, etc.
    name: str  # Nombre descriptivo para display
