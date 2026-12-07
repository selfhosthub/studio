# api/alembic/versions/b8e2d4f7a913_billing_free_plan_and_trial_days.py

"""billing free plan and trial days

Revision ID: b8e2d4f7a913
Revises: a7d3f1c8e2b6
Create Date: 2026-12-07 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'b8e2d4f7a913'
down_revision: Union[str, Sequence[str], None] = 'a7d3f1c8e2b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column('billing_plans', sa.Column('trial_days', sa.Integer(), nullable=True))
    op.drop_column('billing_plans', 'is_default')
    op.add_column('billing_settings', sa.Column('enabled_at', sa.TIMESTAMP(timezone=True), nullable=True))
    op.add_column('billing_settings', sa.Column('portal_configuration_id', sa.String(length=255), nullable=True))
    op.execute("UPDATE billing_settings SET enabled_at = updated_at WHERE enabled = true")
    op.drop_column('billing_settings', 'free_plan_enabled')
    op.drop_column('billing_settings', 'trials_enabled')
    op.drop_column('billing_settings', 'trial_days')

def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
