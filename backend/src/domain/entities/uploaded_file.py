"""
UploadedFile — Entidad pura del dominio.
Representa un archivo subido asociado a una comparación.
Preparado para múltiples estrategias de almacenamiento (Fase 3+).
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from src.domain.enums.storage_type_enum import StorageTypeEnum


@dataclass
class UploadedFile:
    """Entidad de dominio: Archivo subido para comparación."""

    comparison_id: UUID
    file_type: str
    file_name: str
    file_path: str

    # Identidad
    id: UUID = field(default_factory=uuid4)

    # Metadata original del archivo (Ajuste v2)
    original_file_name: Optional[str] = None  # Nombre original antes de renombrar

    # Metadata para auditoría e integridad (Corrección #7)
    file_size: Optional[int] = None           # Tamaño en bytes
    mime_type: Optional[str] = None           # Tipo MIME
    checksum: Optional[str] = None            # SHA-256

    # Storage (Corrección #9) — permite escalar a S3/MINIO sin cambiar modelo
    storage_type: StorageTypeEnum = StorageTypeEnum.LOCAL

    # Auditoría
    uploaded_at: Optional[datetime] = None
