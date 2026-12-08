"""
Schemas de presentación — Comparaciones.
Pydantic v2 para validación HTTP request/response.
Aplica enums estrictos (Correcciones #3 y #4).
"""
from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.period_governance import (
    PeriodValidationError,
    derive_previous_month,
    validate_comparison_period,
)


# ================================================================ #
#  Request Schemas                                                   #
# ================================================================ #

class ComparisonCreate(BaseModel):
    """Schema de entrada para crear una nueva comparación."""

    name: str = Field(..., min_length=1, max_length=255, description="Nombre descriptivo de la comparación")
    provider: ProviderEnum = Field(..., description="Proveedor: CLARO_FIJO | CW | MOVISTAR_FIJO | UFINET")
    month_previous: Optional[date] = Field(
        default=None,
        description="Mes anterior (opcional: se deriva automáticamente como el mes inmediatamente previo a month_current)",
    )
    month_current: date = Field(..., description="Mes actual a auditar (día 1 del mes, formato YYYY-MM-01)")

    @model_validator(mode="after")
    def validate_months(self) -> "ComparisonCreate":
        cleaned_name = self.name.strip()
        if len(cleaned_name) < 3:
            raise ValueError("El nombre de la comparación debe tener al menos 3 caracteres.")
        self.name = cleaned_name

        try:
            derived_prev = derive_previous_month(self.month_current)
            if self.month_previous is None:
                self.month_previous = derived_prev
            validate_comparison_period(self.month_previous, self.month_current)
        except PeriodValidationError as exc:
            raise ValueError(str(exc)) from exc
        return self

    model_config = {"json_schema_extra": {
        "example": {
            "name": "Comparación Junio vs Mayo 2026 - CLARO",
            "provider": "CLARO_FIJO",
            "month_previous": "2026-05-01",
            "month_current": "2026-06-01",
        }
    }}


# ================================================================ #
#  Response Schemas                                                  #
# ================================================================ #

class UploadedFileResponse(BaseModel):
    """Schema de respuesta para un archivo de comparación."""

    id: UUID
    file_type: str
    file_name: str
    original_file_name: Optional[str]
    file_size: Optional[int]
    mime_type: Optional[str] = None
    storage_type: str
    uploaded_at: datetime

    model_config = {"from_attributes": True}


class ComparisonResponse(BaseModel):
    """Schema de respuesta para una comparación."""

    id: UUID
    name: str
    provider: ProviderEnum
    month_previous: date
    month_current: date
    status: ComparisonStatusEnum
    version: int
    is_deleted: bool
    deleted_at: Optional[datetime]
    completed_at: Optional[datetime]
    execution_time_seconds: Optional[int]
    created_at: datetime
    updated_at: datetime
    uploaded_files: list[UploadedFileResponse] = []
    results: Optional[dict] = None

    model_config = {"from_attributes": True}


class PaginatedComparisonResponse(BaseModel):
    """Schema de respuesta paginada para listado de comparaciones."""

    items: list[ComparisonResponse]
    total: int
    page: int
    size: int
    pages: int


class DashboardComparisonItem(BaseModel):
    """Elemento ligero de comparación para el Centro de Control."""

    id: UUID
    name: str
    provider: ProviderEnum
    month_previous: date
    month_current: date
    status: ComparisonStatusEnum
    created_at: datetime
    completed_at: Optional[datetime] = None


class DashboardServiceItem(BaseModel):
    """Resumen compacto por servicio sin blobs de trazabilidad ni arreglos de movimientos."""

    infra: str
    provider: ProviderEnum
    comparison_id: UUID
    comparison_name: str
    status: str
    delta_motor: float
    delta_prefactura: float
    diferencia: float
    fecha: datetime
    month_prev: date
    month_curr: date
    contraprestacion: float


class DashboardKpis(BaseModel):
    """Indicadores globales consolidados para el dashboard."""

    pass_count: int
    fail_count: int
    unique_providers_count: int
    unique_services_count: int
    total_conciliated_value: float
    total_pass_value: float
    total_fail_value: float
    valor_reclamable: float


class DashboardSummaryResponse(BaseModel):
    """Respuesta consolidada del Centro de Control en una sola petición."""

    total_count: int
    status_counts: dict[str, int]
    last_execution_at: Optional[datetime] = None
    recent_activities: list[DashboardComparisonItem]
    last_ten_comparisons: list[DashboardComparisonItem]
    last_completed: Optional[DashboardComparisonItem] = None
    completed_comparisons: list[DashboardComparisonItem]
    unique_providers: list[str]
    unique_services: list[str]
    kpis: DashboardKpis
    service_items: list[DashboardServiceItem]
