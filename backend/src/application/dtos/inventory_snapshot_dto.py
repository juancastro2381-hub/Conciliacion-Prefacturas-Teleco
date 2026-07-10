"""
DTOs de Snapshot de Inventario — Capa de Aplicación.
Objetos de transferencia de datos sin acoplamiento a ORM.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
from uuid import UUID


@dataclass
class CreateInventorySnapshotDTO:
    """DTO de entrada para crear un snapshot."""

    comparison_id: UUID
    snapshot_name: str


@dataclass
class InventorySnapshotItemDTO:
    """DTO de salida para un ítem de snapshot individual."""

    id: UUID
    snapshot_id: UUID
    asset_id: UUID
    asset_type: str
    service_id: Optional[str]
    provider: Optional[str]
    monthly_cost: Optional[float]
    status: Optional[str]
    site_code: Optional[str]
    cost_center_code: Optional[str]


@dataclass
class InventorySnapshotDTO:
    """DTO de salida que representa la cabecera de un snapshot."""

    id: UUID
    comparison_id: UUID
    snapshot_name: str
    created_at: datetime
    items: List[InventorySnapshotItemDTO] = field(default_factory=list)
