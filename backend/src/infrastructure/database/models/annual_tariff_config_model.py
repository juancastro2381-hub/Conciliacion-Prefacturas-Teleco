"""
AnnualTariffConfigModel — Modelo ORM SQLAlchemy 2.x para la tabla annual_tariff_configs.
Permite configurar las tarifas autorizadas e incrementos anuales por proveedor.
"""
import uuid
from datetime import date, datetime
from sqlalchemy import Column, String, Integer, Float, Date, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from src.infrastructure.database.base import Base

class AnnualTariffConfigModel(Base):
    """Modelo ORM para almacenar configuraciones anuales de ajuste tarifario."""

    __tablename__ = "annual_tariff_configs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    year: Mapped[int] = mapped_column(Integer(), nullable=False)
    annual_adjustment_rate: Mapped[float] = mapped_column(Float(), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date(), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<AnnualTariffConfigModel provider={self.provider} year={self.year} rate={self.annual_adjustment_rate}>"
