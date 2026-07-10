"""
ImportJobModel — Modelo ORM SQLAlchemy 2.x para la tabla import_jobs.
Representa un archivo de importación procesado dentro de una sesión.
"""
import uuid
from typing import TYPE_CHECKING, List

from sqlalchemy import ForeignKey, Integer, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.import_session_model import ImportSessionModel
    from src.infrastructure.database.models.import_error_model import ImportErrorModel


class ImportJobModel(Base):
    """Modelo ORM para trabajos de carga masiva individuales."""

    __tablename__ = "import_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("import_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    rows_total: Mapped[int] = mapped_column(Integer(), nullable=False, server_default="0")
    rows_success: Mapped[int] = mapped_column(Integer(), nullable=False, server_default="0")
    rows_error: Mapped[int] = mapped_column(Integer(), nullable=False, server_default="0")

    # --- Relaciones ---
    session: Mapped["ImportSessionModel"] = relationship(back_populates="jobs")
    errors: Mapped[List["ImportErrorModel"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<ImportJobModel id={self.id} file={self.file_name!r}>"
