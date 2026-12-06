# api/alembic/versions/ac988d883475_billing_usage_name.py

"""billing: what one run is called to customers

Revision ID: ac988d883475
Revises: 6e54c152e337
Create Date: 2026-12-02 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ac988d883475'
down_revision: Union[str, Sequence[str], None] = '6e54c152e337'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('billing_settings', sa.Column('usage_name', sa.String(length=40), nullable=True))
    op.add_column('billing_settings', sa.Column('usage_name_plural', sa.String(length=40), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
