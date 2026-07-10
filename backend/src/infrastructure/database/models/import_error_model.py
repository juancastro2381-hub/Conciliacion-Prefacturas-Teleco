"""
ImportErrorModel — Modelo ORM SQLAlchemy 2.x para la tabla import_errors.
Almacena errores específicos de validación por fila y columna.
"""
import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.import_job_model import ImportJobModel


class ImportErrorModel(Base):
    """Modelo ORM para registrar errores de validación de importación masiva."""

    __tablename__ = "import_errors"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("import_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    row_number: Mapped[int] = mapped_column(Integer(), nullable=False)
    column_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str] = mapped_column(Text(), nullable=False)

    # --- Relaciones ---
    job: Mapped["ImportJobModel"] = relationship(back_populates="errors")

    def __repr__(self) -> str:
        return f"<ImportErrorModel job_id={self.job_id} row={self.row_number} msg={self.error_message[:40]!r}>"
