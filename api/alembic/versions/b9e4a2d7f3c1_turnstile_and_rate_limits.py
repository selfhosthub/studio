"""turnstile keys and rate limit counters

Revision ID: b9e4a2d7f3c1
Revises: a8d3f1c6e2b9
Create Date: 2026-12-05 19:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'b9e4a2d7f3c1'
down_revision: Union[str, Sequence[str], None] = 'a8d3f1c6e2b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('email_settings', sa.Column('turnstile_site_key', sa.String(255), nullable=True))
    op.add_column('email_settings', sa.Column('turnstile_secret', sa.Text(), nullable=True))
    op.create_table(
        'rate_limit_counters',
        sa.Column('key', sa.String(255), primary_key=True),
        sa.Column('window_start', sa.TIMESTAMP(timezone=True), primary_key=True),
        sa.Column('count', sa.Integer(), nullable=False),
    )
    op.create_index('ix_rate_limit_counters_window', 'rate_limit_counters', ['window_start'])


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
