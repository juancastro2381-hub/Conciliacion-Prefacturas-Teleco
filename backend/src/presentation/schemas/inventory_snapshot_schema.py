"""
Schemas de presentación — Snapshots de Inventario.
Pydantic v2 para validación HTTP request/response.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ================================================================ #
#  Request Schemas                                                   #
# ================================================================ #

class InventorySnapshotCreate(BaseModel):
    """Schema de entrada para crear un snapshot de inventario."""

    snapshot_name: str = Field(
        ..., min_length=1, max_length=150, description="Nombre descriptivo del snapshot"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "snapshot_name": "Snapshot Inventario Claro Fijo Junio 2026"
            }
        }
    }


# ================================================================ #
#  Response Schemas                                                  #
# ================================================================ #

class InventorySnapshotItemResponse(BaseModel):
    """Schema de respuesta para un ítem individual congelado en el snapshot."""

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

    model_config = {"from_attributes": True}


class InventorySnapshotResponse(BaseModel):
    """Schema de respuesta para la cabecera de un snapshot."""

    id: UUID
    comparison_id: UUID
    snapshot_name: str
    created_at: datetime
    items: List[InventorySnapshotItemResponse] = []

    model_config = {"from_attributes": True}
