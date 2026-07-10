"""
Schemas de presentación — TelecomLines.
Pydantic v2 para validación HTTP request/response.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from src.domain.enums.provider_enum import ProviderEnum


# ================================================================ #
#  Nested schemas for relations                                      #
# ================================================================ #

class SiteSchema(BaseModel):
    id: UUID
    code: str
    name: str

    model_config = {"from_attributes": True}


class CostCenterSchema(BaseModel):
    id: UUID
    code: str
    name: str

    model_config = {"from_attributes": True}


class TechnologySchema(BaseModel):
    id: UUID
    domain: str
    code: str
    name: str

    model_config = {"from_attributes": True}


# ================================================================ #
#  Request Schemas                                                   #
# ================================================================ #

class TelecomLineCreate(BaseModel):
    """Schema de entrada para registrar una nueva línea."""

    service_id: str = Field(..., min_length=1, max_length=150, description="Identificador único del servicio")
    provider: ProviderEnum = Field(..., description="Proveedor / Operador")
    monthly_cost: float = Field(..., ge=0.0, description="Costo mensual contratado")
    site_id: UUID = Field(..., description="UUID del sitio asignado")
    cost_center_id: UUID = Field(..., description="UUID del centro de costos imputado")
    technology_id: Optional[UUID] = Field(None, description="UUID de la tecnología asociada (opcional)")

    model_config = {
        "json_schema_extra": {
            "example": {
                "service_id": "LNK-INTERNET-100MB",
                "provider": "CLARO_FIJO",
                "monthly_cost": 450000.0,
                "site_id": "11111111-1111-1111-1111-111111111111",
                "cost_center_id": "44444444-4444-4444-4444-444444444444",
                "technology_id": None
            }
        }
    }


class TelecomLineUpdate(BaseModel):
    """Schema de entrada para actualizar una línea existente."""

    provider: Optional[ProviderEnum] = Field(None, description="Proveedor / Operador")
    monthly_cost: Optional[float] = Field(None, ge=0.0, description="Costo mensual contratado")
    site_id: Optional[UUID] = Field(None, description="UUID del sitio asignado")
    cost_center_id: Optional[UUID] = Field(None, description="UUID del centro de costos imputado")
    technology_id: Optional[UUID] = Field(None, description="UUID de la tecnología asociada")
    status: Optional[str] = Field(None, description="Estado de la línea (ACTIVO / INACTIVO)")

    model_config = {
        "json_schema_extra": {
            "example": {
                "monthly_cost": 480000.0,
                "status": "ACTIVO"
            }
        }
    }


# ================================================================ #
#  Response Schemas                                                  #
# ================================================================ #

class TelecomLineResponse(BaseModel):
    """Schema de respuesta para un activo de telecomunicaciones."""

    id: UUID
    tenant_id: UUID
    asset_type: str
    site_id: UUID
    cost_center_id: UUID
    status: str
    is_deleted: bool
    created_at: datetime
    updated_at: datetime

    service_id: str
    provider: ProviderEnum
    monthly_cost: float
    technology_id: Optional[UUID]

    # Relaciones cargadas de forma eager
    site: Optional[SiteSchema] = None
    cost_center: Optional[CostCenterSchema] = None
    technology: Optional[TechnologySchema] = None

    @field_validator("monthly_cost", mode="before")
    @classmethod
    def convert_numeric_to_float(cls, v):
        if v is not None:
            return float(v)
        return v

    model_config = {"from_attributes": True}


class PaginatedTelecomLineResponse(BaseModel):
    """Schema de respuesta paginada para listado de líneas."""

    items: list[TelecomLineResponse]
    total: int
    page: int
    size: int
    pages: int
