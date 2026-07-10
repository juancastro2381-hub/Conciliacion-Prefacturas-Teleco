"""
AssetModel — Modelo ORM base de SQLAlchemy 2.x para la tabla assets.
Utiliza Joined Table Inheritance (Herencia de Tabla Unida) para soportar polimorfismo.
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.site_model import SiteModel
    from src.infrastructure.database.models.cost_center_model import CostCenterModel


class AssetModel(Base):
    """Modelo ORM base para todos los activos (Assets)."""

    __tablename__ = "assets"
    __table_args__ = (
        Index("ix_assets_tenant_type", "tenant_id", "asset_type", "is_deleted"),
    )

    # --- Identidad ---
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    # --- Tenencia (Multitenancy) ---
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)

    # --- Discriminador de Herencia ---
    asset_type: Mapped[str] = mapped_column(String(50), nullable=False)

    # --- Relaciones y FKs ---
    site_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sites.id", ondelete="RESTRICT"),
        nullable=False,
    )
    cost_center_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cost_centers.id", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="ACTIVO"
    )

    # --- Soft Delete ---
    is_deleted: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="FALSE"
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

    # --- Relaciones ORM ---
    site: Mapped["SiteModel"] = relationship(lazy="joined")
    cost_center: Mapped["CostCenterModel"] = relationship(lazy="joined")

    __mapper_args__ = {
        "polymorphic_on": "asset_type",
        "polymorphic_identity": "ASSET",
    }

    def __repr__(self) -> str:
        return f"<AssetModel id={self.id} type={self.asset_type!r} status={self.status!r}>"
