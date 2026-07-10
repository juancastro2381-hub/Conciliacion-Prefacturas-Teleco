"""
InventorySnapshotItemModel — Modelo ORM SQLAlchemy 2.x para la tabla inventory_snapshot_items.
Representa los ítems individuales congelados de un snapshot de inventario.
"""
import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Index, Numeric, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.inventory_snapshot_model import InventorySnapshotModel


class InventorySnapshotItemModel(Base):
    """Modelo ORM para el detalle inmutable de los snapshots de inventario."""

    __tablename__ = "inventory_snapshot_items"
    __table_args__ = (
        Index("ix_snapshot_items_search", "snapshot_id", "service_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )

    # --- Atributos de Activo Congelados ---
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(50), nullable=False)

    # Propiedades específicas de telecom_lines
    service_id: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    monthly_cost: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Códigos de Site y Centro de Costo desnormalizados para inmutabilidad total
    site_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    cost_center_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # --- Relaciones ORM ---
    snapshot: Mapped["InventorySnapshotModel"] = relationship(back_populates="items")

    def __repr__(self) -> str:
        return (
            f"<InventorySnapshotItemModel id={self.id} "
            f"service_id={self.service_id!r} cost={self.monthly_cost}>"
        )
