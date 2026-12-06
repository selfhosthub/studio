# api/alembic/versions/0a1303e1a66f_subscription_synced_at.py

"""subscriptions.synced_at: when the row last matched the payment provider

Revision ID: 0a1303e1a66f
Revises: 31f66177c678
Create Date: 2026-12-02 12:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0a1303e1a66f'
down_revision: Union[str, Sequence[str], None] = '31f66177c678'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('subscriptions', sa.Column('synced_at', sa.TIMESTAMP(timezone=True), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
