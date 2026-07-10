"""
MasterCatalogModel — Modelo ORM SQLAlchemy 2.x para la tabla master_catalogs.
Permite gestionar catálogos maestros desacoplados.
"""
import uuid
from sqlalchemy import String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base


class MasterCatalogModel(Base):
    """Modelo ORM para el catálogo maestro desacoplado."""

    __tablename__ = "master_catalogs"
    __table_args__ = (
        UniqueConstraint("domain", "code", name="uq_master_catalogs"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    domain: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    def __repr__(self) -> str:
        return f"<MasterCatalogModel id={self.id} domain={self.domain!r} code={self.code!r}>"
