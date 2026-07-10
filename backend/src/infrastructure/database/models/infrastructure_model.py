"""
InfrastructureModel — Modelo ORM para la tabla infrastructures.
Catálogo fijo de 8 tipos de infraestructura.
ID es SMALLINT (no UUID) — Corrección #2.
"""
from sqlalchemy import SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base


class InfrastructureModel(Base):
    """
    Modelo ORM para el catálogo de tipos de infraestructura.
    IDs fijos: 1=DATOS, 2=INTERWAN, ..., 8=FIBRA_OPTICA.
    """

    __tablename__ = "infrastructures"
    __table_args__ = (
        UniqueConstraint("code", name="uq_infrastructures_code"),
    )

    # SMALLINT — no UUID, catálogo fijo con IDs 1-8
    id: Mapped[int] = mapped_column(
        SmallInteger(),
        primary_key=True,
        autoincrement=False,  # IDs son fijos, no auto-generados
    )
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    def __repr__(self) -> str:
        return f"<InfrastructureModel id={self.id} code={self.code!r}>"
