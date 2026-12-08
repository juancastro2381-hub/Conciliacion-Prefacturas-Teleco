"""phase_f_schema_hygiene_and_indexes

Revision ID: d4f1a2b3c901
Revises: c94e82f10b3a
Create Date: 2026-12-08 01:35:00.000000

Adds composite operational lookup indexes and forward-enforced NOT VALID CHECK
constraints on period bounds so existing archived legacy rows are never
mutated or invalidated while all new writes are strictly validated at DB level.

Note: Unique active `(provider, month_previous, month_current)` enforcement
and `WIN1252 -> UTF8` database recreation remain explicitly gated on a
Product Owner maintenance/archival window because `teleco_db` holds 3 legacy
completed duplicate groups (`2026-03-01 -> 2026-04-01`).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d4f1a2b3c901"
down_revision: Union[str, None] = "c94e82f10b3a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_comparisons_active_created_at",
        "comparisons",
        [sa.text("created_at DESC")],
        unique=False,
        postgresql_where=sa.text("is_deleted = false"),
    )
    op.create_index(
        "ix_comparisons_active_provider_period",
        "comparisons",
        ["provider", "month_previous", "month_current"],
        unique=False,
        postgresql_where=sa.text("is_deleted = false"),
    )
    op.create_index(
        "ix_uploaded_files_comp_type",
        "uploaded_files",
        ["comparison_id", "file_type"],
        unique=False,
    )
    op.create_index(
        "ix_comparison_logs_comp_created",
        "comparison_logs",
        ["comparison_id", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_annual_tariff_provider_year",
        "annual_tariff_configs",
        ["provider", "year"],
        unique=False,
    )

    op.execute(
        "ALTER TABLE comparisons ADD CONSTRAINT ck_comparisons_period_day_one "
        "CHECK (EXTRACT(DAY FROM month_previous) = 1 AND EXTRACT(DAY FROM month_current) = 1) NOT VALID"
    )
    op.execute(
        "ALTER TABLE comparisons ADD CONSTRAINT ck_comparisons_period_order "
        "CHECK (month_previous < month_current) NOT VALID"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE comparisons DROP CONSTRAINT IF EXISTS ck_comparisons_period_order")
    op.execute("ALTER TABLE comparisons DROP CONSTRAINT IF EXISTS ck_comparisons_period_day_one")

    op.drop_index("ix_annual_tariff_provider_year", table_name="annual_tariff_configs")
    op.drop_index("ix_comparison_logs_comp_created", table_name="comparison_logs")
    op.drop_index("ix_uploaded_files_comp_type", table_name="uploaded_files")
    op.drop_index("ix_comparisons_active_provider_period", table_name="comparisons")
    op.drop_index("ix_comparisons_active_created_at", table_name="comparisons")
