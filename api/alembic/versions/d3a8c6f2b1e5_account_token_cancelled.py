"""account tokens: cancelled separately from used

Revision ID: d3a8c6f2b1e5
Revises: c2f7b5e1a9d4
Create Date: 2026-12-05 22:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'd3a8c6f2b1e5'
down_revision: Union[str, Sequence[str], None] = 'c2f7b5e1a9d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('account_tokens', sa.Column('cancelled_at', sa.TIMESTAMP(timezone=True), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
