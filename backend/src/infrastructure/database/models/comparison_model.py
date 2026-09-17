"""
ComparisonModel — Modelo ORM SQLAlchemy 2.x para la tabla comparisons.
Incluye todos los campos de Fase 1 v2 con los ajustes finales.
"""
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    Integer,
    String,
    func,
    text,
    JSON,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
    from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
    from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel


class ComparisonModel(Base):
    """Modelo ORM para la tabla comparisons."""

    __tablename__ = "comparisons"
    __table_args__ = (
        CheckConstraint(
            "provider IN ('CLARO_FIJO', 'CW', 'MOVISTAR_FIJO', 'UFINET')",
            name="ck_comparisons_provider",
        ),
        CheckConstraint(
            "status IN ('BORRADOR', 'PROCESANDO', 'COMPLETADA', 'ERROR')",
            name="ck_comparisons_status",
        ),
        Index("ix_comparisons_is_deleted", "is_deleted"),
        Index("ix_comparisons_provider", "provider"),
        Index("ix_comparisons_status", "status"),
        Index("ix_comparisons_created_at", "created_at"),
    )

    # --- Identidad ---
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    # --- Datos de negocio ---
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    month_previous: Mapped[date] = mapped_column(Date(), nullable=False)
    month_current: Mapped[date] = mapped_column(Date(), nullable=False)

    # --- Estado y versión ---
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="BORRADOR"
    )
    version: Mapped[int] = mapped_column(
        Integer(), nullable=False, server_default="1"
    )  # Ajuste v2

    # --- Soft Delete (Corrección #5) ---
    is_deleted: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="FALSE"
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # --- Métricas Fase 6+ (Corrección #8) ---
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    execution_time_seconds: Mapped[Optional[int]] = mapped_column(
        Integer(), nullable=True
    )
    results: Mapped[Optional[dict]] = mapped_column(
        JSON, nullable=True
    )

    # --- Auditoría ---
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # --- Relaciones ---
    uploaded_files: Mapped[list["UploadedFileModel"]] = relationship(
        back_populates="comparison",
        cascade="all, delete-orphan",
        lazy="select",
    )
    logs: Mapped[list["ComparisonLogModel"]] = relationship(
        back_populates="comparison",
        cascade="all, delete-orphan",
        lazy="select",
        order_by="ComparisonLogModel.created_at.desc()",
    )
    revalidations: Mapped[list["ComparisonRevalidationModel"]] = relationship(
        back_populates="comparison",
        passive_deletes="all",
        lazy="select",
        order_by="ComparisonRevalidationModel.revalidation_number.asc()",
    )

    def __repr__(self) -> str:
        return f"<ComparisonModel id={self.id} name={self.name!r} status={self.status}>"
