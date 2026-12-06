"""billing plan highlight

Revision ID: c3e8f15a7b42
Revises: b7c41e9d2a10
Create Date: 2026-12-03 10:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3e8f15a7b42'
down_revision: Union[str, Sequence[str], None] = 'b7c41e9d2a10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('billing_plans', sa.Column('highlight', sa.String(length=40), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
