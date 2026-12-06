# api/alembic/versions/b7c41e9d2a10_billing_run_credits.py

"""billing: run packs and carried-over runs

Revision ID: b7c41e9d2a10
Revises: 6426b3664192
Create Date: 2026-12-03 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'b7c41e9d2a10'
down_revision: Union[str, Sequence[str], None] = '6426b3664192'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('billing_settings', sa.Column('run_rollover', sa.String(length=16), server_default=sa.text("'reset'"), nullable=False))
    op.add_column('billing_settings', sa.Column('run_rollover_cap', sa.Integer(), nullable=True))
    op.add_column('billing_settings', sa.Column('run_pack_expiry_months', sa.Integer(), server_default=sa.text('12'), nullable=True))
    op.alter_column('billing_settings', 'run_pack_expiry_months', server_default=None)
    op.create_table('run_credits',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('runs', sa.Integer(), nullable=False),
        sa.Column('used', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('expires_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('window_start', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('plan_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('provider_ref', sa.String(length=255), nullable=True),
        sa.Column('revoked_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['plan_id'], ['billing_plans.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('provider_ref'),
        sa.UniqueConstraint('organization_id', 'kind', 'window_start', name='uix_run_credit_org_kind_window'),
    )
    op.create_index('ix_run_credits_org', 'run_credits', ['organization_id'], unique=False)


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
