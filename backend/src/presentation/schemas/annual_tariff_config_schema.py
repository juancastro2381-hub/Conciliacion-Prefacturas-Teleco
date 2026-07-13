"""
Schemas de presentación — Configuraciones tarifarias anuales.
Pydantic v2 para validación HTTP request/response.
"""
from datetime import date, datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field
from src.domain.enums.provider_enum import ProviderEnum

class AnnualTariffConfigCreate(BaseModel):
    """Schema de entrada para crear una nueva configuración de tarifa anual."""

    provider: ProviderEnum = Field(..., description="Proveedor de telecomunicaciones")
    year: int = Field(..., ge=2000, le=2100, description="Año de vigencia")
    annual_adjustment_rate: float = Field(..., ge=0.0, le=1.0, description="Tasa de ajuste anual autorizada (ej: 0.1015 para 10.15%)")
    effective_from: date = Field(..., description="Fecha de entrada en vigencia")
    description: Optional[str] = Field(None, max_length=255, description="Descripción o motivo del ajuste")

    model_config = {
        "json_schema_extra": {
            "example": {
                "provider": "CW",
                "year": 2026,
                "annual_adjustment_rate": 0.1015,
                "effective_from": "2026-01-01",
                "description": "Incremento por IPC Colombia 2026"
            }
        }
    }

class AnnualTariffConfigUpdate(BaseModel):
    """Schema de entrada para actualizar una configuración de tarifa anual."""

    annual_adjustment_rate: Optional[float] = Field(None, ge=0.0, le=1.0, description="Tasa de ajuste anual autorizada")
    effective_from: Optional[date] = Field(None, description="Fecha de entrada en vigencia")
    description: Optional[str] = Field(None, max_length=255, description="Descripción o motivo del ajuste")

class AnnualTariffConfigResponse(BaseModel):
    """Schema de respuesta para configuraciones tarifarias anuales."""

    id: UUID
    provider: ProviderEnum
    year: int
    annual_adjustment_rate: float
    effective_from: date
    description: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
