"""
ComparisonLogModel — Modelo ORM SQLAlchemy 2.x para la tabla comparison_logs.
Registra eventos de auditoría. Índice compuesto DESC en created_at (Ajuste v2).
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.comparison_model import ComparisonModel


class ComparisonLogModel(Base):
    """Modelo ORM para la tabla comparison_logs."""

    __tablename__ = "comparison_logs"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('INFO', 'WARNING', 'ERROR')",
            name="ck_comparison_logs_severity",
        ),
        # Índice compuesto con created_at DESC (Ajuste v2 — Corrección #4)
        # Nota: el índice DESC real se crea en la migración Alembic
        Index("ix_comparison_logs_comparison_id", "comparison_id"),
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

    # --- Datos del evento ---
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="INFO"
    )  # Ajuste v2
    message: Mapped[str] = mapped_column(Text(), nullable=False)

    # --- Auditoría ---
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # --- Relación inversa ---
    comparison: Mapped["ComparisonModel"] = relationship(back_populates="logs")

    def __repr__(self) -> str:
        return (
            f"<ComparisonLogModel id={self.id} "
            f"event={self.event_type} severity={self.severity}>"
        )
