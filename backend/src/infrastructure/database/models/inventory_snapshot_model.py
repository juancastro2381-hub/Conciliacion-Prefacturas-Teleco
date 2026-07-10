"""
InventorySnapshotModel — Modelo ORM SQLAlchemy 2.x para la tabla inventory_snapshots.
Representa la cabecera de la versión congelada del inventario para una comparación.
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, List

from sqlalchemy import DateTime, ForeignKey, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

if TYPE_CHECKING:
    from src.infrastructure.database.models.comparison_model import ComparisonModel
    from src.infrastructure.database.models.inventory_snapshot_item_model import InventorySnapshotItemModel


class InventorySnapshotModel(Base):
    """Modelo ORM para la cabecera de los snapshots de inventario."""

    __tablename__ = "inventory_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    comparison_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comparisons.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_name: Mapped[str] = mapped_column(String(150), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # --- Relaciones ORM ---
    comparison: Mapped["ComparisonModel"] = relationship(lazy="joined")
    items: Mapped[List["InventorySnapshotItemModel"]] = relationship(
        back_populates="snapshot",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<InventorySnapshotModel id={self.id} comparison_id={self.comparison_id} name={self.snapshot_name!r}>"
