"""
DTOs de Importación Masiva de Inventario — Capa de Aplicación.
Objetos de transferencia para el pipeline de carga masiva.
"""
from dataclasses import dataclass, field
from typing import List, Optional
from uuid import UUID


@dataclass
class ImportErrorDTO:
    """Representa un error de validación individual por fila/columna."""

    row_number: int
    column_name: Optional[str]
    error_message: str


@dataclass
class BulkImportResultDTO:
    """Resultado completo del pipeline de importación masiva."""

    session_id: UUID
    status: str
    rows_total: int
    rows_success: int
    rows_error: int
    errors: List[ImportErrorDTO] = field(default_factory=list)
