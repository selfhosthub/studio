# api/alembic/versions/6e54c152e337_billing_plan_color.py

"""billing: a plan's display color

Revision ID: 6e54c152e337
Revises: cc01ecb22709
Create Date: 2026-12-02 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6e54c152e337'
down_revision: Union[str, Sequence[str], None] = 'cc01ecb22709'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('billing_plans', sa.Column('color', sa.String(length=7), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
