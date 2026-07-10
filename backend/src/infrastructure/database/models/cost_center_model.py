"""
CostCenterModel — Modelo ORM SQLAlchemy 2.x para la tabla cost_centers.
Permite gestionar la imputación de centros de costos para los activos.
"""
import uuid
from sqlalchemy import String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base


class CostCenterModel(Base):
    """Modelo ORM para la tabla cost_centers."""

    __tablename__ = "cost_centers"
    __table_args__ = (
        UniqueConstraint("code", name="uq_cost_centers_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    def __repr__(self) -> str:
        return f"<CostCenterModel id={self.id} code={self.code!r} name={self.name!r}>"
