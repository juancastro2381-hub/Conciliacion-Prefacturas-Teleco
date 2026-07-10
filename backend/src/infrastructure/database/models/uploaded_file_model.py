"""
UploadedFileModel — Modelo ORM SQLAlchemy 2.x para la tabla uploaded_files.
Incluye metadata completa y storage_type abstracto (Correcciones #7, #9).
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.comparison_model import ComparisonModel


class UploadedFileModel(Base):
    """Modelo ORM para la tabla uploaded_files."""

    __tablename__ = "uploaded_files"
    __table_args__ = (
        CheckConstraint(
            "storage_type IN ('LOCAL', 'S3', 'MINIO')",
            name="ck_uploaded_files_storage_type",
        ),
        Index("ix_uploaded_files_comparison_id", "comparison_id"),
        Index("ix_uploaded_files_file_type", "file_type"),
    )

    # --- Identidad ---
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    # --- Relación ---
    comparison_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comparisons.id", ondelete="CASCADE"),
        nullable=False,
    )

    # --- Datos del archivo ---
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_file_name: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True
    )  # Ajuste v2: nombre original antes de renombrar
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)

    # --- Metadata (Corrección #7) ---
    file_size: Mapped[Optional[int]] = mapped_column(BigInteger(), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    checksum: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # --- Storage type (Corrección #9) ---
    storage_type: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="LOCAL"
    )

    # --- Auditoría ---
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # --- Relación inversa ---
    comparison: Mapped["ComparisonModel"] = relationship(back_populates="uploaded_files")

    def __repr__(self) -> str:
        return f"<UploadedFileModel id={self.id} file_name={self.file_name!r} storage={self.storage_type}>"
