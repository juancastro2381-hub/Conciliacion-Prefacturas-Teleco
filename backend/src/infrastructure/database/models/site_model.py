"""
SiteModel — Modelo ORM SQLAlchemy 2.x para la tabla sites.
Permite gestionar la localización física de los activos.
"""
import uuid
from sqlalchemy import String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base


class SiteModel(Base):
    """Modelo ORM para la tabla sites."""

    __tablename__ = "sites"
    __table_args__ = (
        UniqueConstraint("code", name="uq_sites_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    def __repr__(self) -> str:
        return f"<SiteModel id={self.id} code={self.code!r} name={self.name!r}>"
