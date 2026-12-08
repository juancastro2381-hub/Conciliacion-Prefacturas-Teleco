"""
UploadedFileDTO — Objeto de transferencia para archivos cargados.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from uuid import UUID


@dataclass
class UploadedFileDTO:
    """DTO para representar un archivo cargado en una comparación."""

    id: UUID
    comparison_id: UUID
    file_type: str
    file_name: str
    original_file_name: Optional[str]
    file_path: str
    file_size: Optional[int]
    storage_type: str
    uploaded_at: datetime
    mime_type: Optional[str] = None
