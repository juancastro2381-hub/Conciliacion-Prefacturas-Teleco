# -*- coding: utf-8 -*-
"""001 - Initial Schema

Crea el esquema inicial completo de la Fase 1 v2:
  - infrastructures  (SMALLINT PK, catálogo fijo 8 registros)
  - comparisons      (UUID PK, soft delete, métricas, version)
  - uploaded_files   (UUID PK, metadata, storage_type)
  - comparison_logs  (UUID PK, severity, índice compuesto DESC)

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-06-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

# revision identifiers
revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---------------------------------------------------------- #
    #  Extensión pgcrypto — necesaria para gen_random_uuid()      #
    # ---------------------------------------------------------- #
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    # ---------------------------------------------------------- #
    #  Tabla: infrastructures                                      #
    #  SMALLINT PK fijo. Corrección #2.                           #
    # ---------------------------------------------------------- #
    op.create_table(
        "infrastructures",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_infrastructures"),
        sa.UniqueConstraint("code", name="uq_infrastructures_code"),
    )

    # ---------------------------------------------------------- #
    #  Tabla: comparisons                                          #
    #  Ajuste v2: version INTEGER. Correcciones #3, #4, #5, #8.  #
    # ---------------------------------------------------------- #
    op.create_table(
        "comparisons",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("month_previous", sa.Date(), nullable=False),
        sa.Column("month_current", sa.Date(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=50),
            server_default="BORRADOR",
            nullable=False,
        ),
        # Ajuste v2 — version control optimista
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        # Corrección #5 — Soft Delete
        sa.Column("is_deleted", sa.Boolean(), server_default="FALSE", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        # Corrección #8 — Métricas para Fase 6+
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("execution_time_seconds", sa.Integer(), nullable=True),
        # Auditoría
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        # Constraints
        sa.CheckConstraint(
            "provider IN ('CLARO_FIJO', 'CW', 'MOVISTAR_FIJO', 'UFINET')",
            name="ck_comparisons_provider",
        ),
        sa.CheckConstraint(
            "status IN ('BORRADOR', 'PROCESANDO', 'COMPLETADA', 'ERROR')",
            name="ck_comparisons_status",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_comparisons"),
    )
    # Índices de comparisons
    op.create_index("ix_comparisons_is_deleted", "comparisons", ["is_deleted"])
    op.create_index("ix_comparisons_provider", "comparisons", ["provider"])
    op.create_index("ix_comparisons_status", "comparisons", ["status"])
    op.create_index("ix_comparisons_created_at", "comparisons", ["created_at"])

    # ---------------------------------------------------------- #
    #  Tabla: uploaded_files                                       #
    #  Correcciones #7 (metadata), #9 (storage_type).             #
    #  Ajuste v2: original_file_name.                             #
    # ---------------------------------------------------------- #
    op.create_table(
        "uploaded_files",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("comparison_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_type", sa.String(length=50), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        # Ajuste v2 — nombre original antes de renombrar
        sa.Column("original_file_name", sa.String(length=255), nullable=True),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        # Corrección #7 — Metadata
        sa.Column("file_size", sa.BigInteger(), nullable=True),
        sa.Column("mime_type", sa.String(length=100), nullable=True),
        sa.Column("checksum", sa.String(length=128), nullable=True),
        # Corrección #9 — Storage abstraction
        sa.Column(
            "storage_type",
            sa.String(length=50),
            server_default="LOCAL",
            nullable=False,
        ),
        # Auditoría
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        # Constraints
        sa.CheckConstraint(
            "storage_type IN ('LOCAL', 'S3', 'MINIO')",
            name="ck_uploaded_files_storage_type",
        ),
        sa.ForeignKeyConstraint(
            ["comparison_id"],
            ["comparisons.id"],
            name="fk_uploaded_files_comparison_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_uploaded_files"),
    )
    op.create_index("ix_uploaded_files_comparison_id", "uploaded_files", ["comparison_id"])
    op.create_index("ix_uploaded_files_file_type", "uploaded_files", ["file_type"])

    # ---------------------------------------------------------- #
    #  Tabla: comparison_logs                                      #
    #  Corrección #6 (nueva tabla). Ajuste v2: severity.          #
    #  Ajuste v2: índice compuesto (comparison_id, created_at DESC)#
    # ---------------------------------------------------------- #
    op.create_table(
        "comparison_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("comparison_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        # Ajuste v2 — severity
        sa.Column(
            "severity",
            sa.String(length=20),
            server_default="INFO",
            nullable=False,
        ),
        sa.Column("message", sa.Text(), nullable=False),
        # Auditoría
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        # Constraints
        sa.CheckConstraint(
            "severity IN ('INFO', 'WARNING', 'ERROR')",
            name="ck_comparison_logs_severity",
        ),
        sa.ForeignKeyConstraint(
            ["comparison_id"],
            ["comparisons.id"],
            name="fk_comparison_logs_comparison_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_comparison_logs"),
    )

    # Índice compuesto con created_at DESC — Ajuste v2 (Corrección #4)
    op.execute(
        """
        CREATE INDEX ix_comparison_logs_comparison_id_created_at
        ON comparison_logs (comparison_id, created_at DESC)
        """
    )

    # ---------------------------------------------------------- #
    #  Seed: infrastructures — 8 registros oficiales              #
    #  Corrección #1 (DATOS faltaba). IDs fijos 1-8.             #
    # ---------------------------------------------------------- #
    op.execute(
        """
        INSERT INTO infrastructures (id, code, name) VALUES
            (1, 'DATOS',                  'DATOS'),
            (2, 'INTERWAN',               'INTERWAN'),
            (3, 'VIDEO',                  'VIDEO'),
            (4, 'VOZ',                    'VOZ'),
            (5, 'MIXTO',                  'MIXTO'),
            (6, 'SERVICIO_PUERTO_OPTICO', 'SERVICIO PUERTO ÓPTICO'),
            (7, 'UNIDADES_RACK',          'UNIDADES RACK'),
            (8, 'FIBRA_OPTICA',           'FIBRA ÓPTICA')
        ON CONFLICT (id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_table("comparison_logs")
    op.drop_table("uploaded_files")
    op.drop_table("comparisons")
    op.drop_table("infrastructures")
    op.execute("DROP EXTENSION IF EXISTS pgcrypto")
