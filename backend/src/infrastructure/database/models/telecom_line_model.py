"""
TelecomLineModel — Modelo ORM SQLAlchemy 2.x para la tabla telecom_lines.
Hereda de AssetModel usando Joined Table Inheritance.
"""
import uuid
from typing import TYPE_CHECKING, Optional
from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.models.asset_model import AssetModel

if TYPE_CHECKING:
    from src.infrastructure.database.models.master_catalog_model import MasterCatalogModel


class TelecomLineModel(AssetModel):
    """Modelo ORM para enlaces de telecomunicaciones."""

    __tablename__ = "telecom_lines"

    asset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("assets.id", ondelete="CASCADE"),
        primary_key=True,
    )

    service_id: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    
    technology_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("master_catalogs.id", ondelete="SET NULL"),
        nullable=True,
    )

    monthly_cost: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    # --- Relaciones ORM ---
    technology: Mapped[Optional["MasterCatalogModel"]] = relationship(lazy="joined")

    __mapper_args__ = {
        "polymorphic_identity": "TELECOM_LINE",
    }

    def __repr__(self) -> str:
        return f"<TelecomLineModel id={self.id} service_id={self.service_id!r} monthly_cost={self.monthly_cost}>"
