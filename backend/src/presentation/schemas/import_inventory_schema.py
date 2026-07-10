"""
Schemas de presentación — Importación Masiva de Inventario.
Pydantic v2 para validación HTTP request/response.
"""
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ImportErrorResponse(BaseModel):
    """Representación de un error de validación de fila/columna."""

    row_number: int = Field(..., description="Número de fila (1-indexed) en el Excel")
    column_name: Optional[str] = Field(None, description="Nombre o letra de la columna")
    error_message: str = Field(..., description="Mensaje explicativo del error de validación")

    model_config = {"from_attributes": True}


class BulkImportResultResponse(BaseModel):
    """Resultado devuelto tras procesar la importación del Excel."""

    session_id: UUID = Field(..., description="UUID de la sesión de importación creada")
    status: str = Field(..., description="Estado de la sesión (PROCESADO, PROCESADO_CON_ERRORES, ERROR)")
    rows_total: int = Field(..., description="Número total de filas detectadas")
    rows_success: int = Field(..., description="Número total de activos cargados con éxito")
    rows_error: int = Field(..., description="Número total de errores registrados")
    errors: List[ImportErrorResponse] = Field(default_factory=list, description="Lista detallada de errores")

    model_config = {"from_attributes": True}
