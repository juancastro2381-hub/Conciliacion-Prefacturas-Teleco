"""create_comparison_revalidations_table

Revision ID: c94e82f10b3a
Revises: ff9cca591047
Create Date: 2026-09-17 04:37:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c94e82f10b3a'
down_revision: Union[str, None] = 'ff9cca591047'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'comparison_revalidations',
        sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('comparison_id', sa.UUID(), nullable=False),
        sa.Column('revalidation_number', sa.Integer(), server_default=sa.text('1'), nullable=False),
        sa.Column('revalidated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('engine_version', sa.String(length=50), nullable=False),
        sa.Column('engine_build_id', sa.String(length=64), nullable=False),
        sa.Column('rules_version', sa.String(length=50), nullable=False),
        sa.Column('parser_version', sa.String(length=50), nullable=False),
        sa.Column('commercial_calendar_version', sa.String(length=50), nullable=False),
        sa.Column('movement_contract_version', sa.String(length=50), nullable=False),
        sa.Column('tolerance_model_version', sa.String(length=50), nullable=False),
        sa.Column('tolerance_base_cop', sa.Numeric(precision=10, scale=2), server_default=sa.text('1.00'), nullable=False),
        sa.Column('annual_ipc_rate', sa.Float(), server_default=sa.text('0.0'), nullable=False),
        sa.Column('annual_ipc_config_id', sa.UUID(), nullable=True),
        sa.Column('configuration_fingerprint', sa.String(length=64), nullable=False),
        sa.Column('input_files_digest', sa.String(length=64), nullable=False),
        sa.Column('files_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('original_lifecycle_status', sa.String(length=50), nullable=False),
        sa.Column('recalculated_lifecycle_status', sa.String(length=50), nullable=False),
        sa.Column('original_financial_status', sa.String(length=50), nullable=False),
        sa.Column('recalculated_financial_status', sa.String(length=50), nullable=False),
        sa.Column('has_financial_status_change', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('has_financial_difference', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('recalculated_results', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('differences_versus_original', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('primary_root_cause', sa.String(length=100), nullable=False),
        sa.Column('secondary_root_causes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column('revalidation_reason', sa.String(length=255), nullable=False),
        sa.Column('provenance', sa.String(length=100), server_default=sa.text("'AUTHORITATIVE_SHADOW_PIPELINE'"), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['comparison_id'], ['comparisons.id'], ondelete='RESTRICT'),
    )
    op.create_index('ix_comparison_revalidations_comparison_id', 'comparison_revalidations', ['comparison_id'], unique=False)
    op.create_index('ix_comparison_revalidations_fingerprint', 'comparison_revalidations', ['configuration_fingerprint'], unique=False)
    op.create_unique_constraint(
        'uq_comparison_revalidations_provenance',
        'comparison_revalidations',
        ['comparison_id', 'configuration_fingerprint', 'input_files_digest']
    )
    op.create_unique_constraint(
        'uq_comparison_revalidations_seq',
        'comparison_revalidations',
        ['comparison_id', 'revalidation_number']
    )


def downgrade() -> None:
    op.drop_constraint('uq_comparison_revalidations_seq', 'comparison_revalidations', type_='unique')
    op.drop_constraint('uq_comparison_revalidations_provenance', 'comparison_revalidations', type_='unique')
    op.drop_index('ix_comparison_revalidations_fingerprint', table_name='comparison_revalidations')
    op.drop_index('ix_comparison_revalidations_comparison_id', table_name='comparison_revalidations')
    op.drop_table('comparison_revalidations')
