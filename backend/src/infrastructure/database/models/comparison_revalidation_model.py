"""
ComparisonRevalidationModel — Modelo ORM SQLAlchemy 2.x para la tabla comparison_revalidations.
Persistencia aditiva, versionada y append-only de auditorías y revalidaciones históricas (Fase 8B).
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.base import Base

JSON_TYPE = JSONB().with_variant(JSON(), "sqlite")

if TYPE_CHECKING:
    from src.infrastructure.database.models.comparison_model import ComparisonModel


class ComparisonRevalidationModel(Base):
    """
    Modelo ORM para la tabla comparison_revalidations.
    Gobernanza estrictamente append-only: Prohibidos UPDATEs y DELETEs.
    Relación de protección con ComparisonModel vía ON DELETE RESTRICT.
    """

    __tablename__ = "comparison_revalidations"
    __table_args__ = (
        Index("ix_comparison_revalidations_comparison_id", "comparison_id"),
        Index("ix_comparison_revalidations_fingerprint", "configuration_fingerprint"),
        # Idempotencia Técnica Criptográfica
        UniqueConstraint(
            "comparison_id",
            "configuration_fingerprint",
            "input_files_digest",
            name="uq_comparison_revalidations_provenance",
        ),
        # Unicidad de Versión Secuencial Humana
        UniqueConstraint(
            "comparison_id",
            "revalidation_number",
            name="uq_comparison_revalidations_seq",
        ),
    )

    # --- Identidad Primaria ---
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    # --- Clave Foránea Segura: Prohibido CASCADE DELETE ---
    comparison_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comparisons.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # --- Número Secuencial y Marcas Temporales ---
    revalidation_number: Mapped[int] = mapped_column(
        Integer(), nullable=False, default=1
    )
    revalidated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # --- Identidad Inmutable de Código y Versiones del Motor ---
    engine_version: Mapped[str] = mapped_column(String(50), nullable=False)
    engine_build_id: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # Git Commit SHA verificado con git status --porcelain limpio
    rules_version: Mapped[str] = mapped_column(String(50), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(50), nullable=False)
    commercial_calendar_version: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    movement_contract_version: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    tolerance_model_version: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    tolerance_base_cop: Mapped[float] = mapped_column(
        Numeric(10, 2), nullable=False, default=1.00
    )

    # --- Parámetros de Negocio e Insumos Criptográficos ---
    annual_ipc_rate: Mapped[float] = mapped_column(
        Float(), nullable=False, default=0.0
    )
    annual_ipc_config_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    configuration_fingerprint: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    input_files_digest: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # SHA-256 compuesto de los archivos de entrada
    files_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSON_TYPE, nullable=False
    )  # Metadatos de cada archivo

    # --- 1. Separación Semántica: Estado del Ciclo de Vida ---
    original_lifecycle_status: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # Valor histórico de comparisons.status ('COMPLETADA')
    recalculated_lifecycle_status: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # 'COMPLETADA' / 'ERROR'

    # --- 2. Separación Semántica: Resultado Financiero ---
    original_financial_status: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # 'PASS' / 'FAIL' consolidado original
    recalculated_financial_status: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # 'PASS' / 'FAIL' consolidado recálculo
    has_financial_status_change: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, default=False
    )
    has_financial_difference: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, default=False
    )

    # --- Evidencia Numérica Inmutable (NO es un motor secundario) ---
    recalculated_results: Mapped[Dict[str, Any]] = mapped_column(
        JSON_TYPE, nullable=False
    )
    differences_versus_original: Mapped[Dict[str, Any]] = mapped_column(
        JSON_TYPE, nullable=False
    )

    # --- Clasificación de Causa Raíz y Trazabilidad ---
    primary_root_cause: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    secondary_root_causes: Mapped[List[str]] = mapped_column(
        JSON_TYPE, nullable=False, default=list
    )
    revalidation_reason: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    provenance: Mapped[str] = mapped_column(
        String(100), nullable=False, default="AUTHORITATIVE_SHADOW_PIPELINE"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # --- Relación Inversa (Sin Cascade Delete) ---
    comparison: Mapped["ComparisonModel"] = relationship(
        "ComparisonModel",
        back_populates="revalidations",
    )

    def __repr__(self) -> str:
        return (
            f"<ComparisonRevalidationModel id={self.id} "
            f"comparison_id={self.comparison_id} "
            f"rev_num={self.revalidation_number} "
            f"fin_status={self.recalculated_financial_status}>"
        )
