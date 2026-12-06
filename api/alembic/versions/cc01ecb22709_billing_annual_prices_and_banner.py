# api/alembic/versions/cc01ecb22709_billing_annual_prices_and_banner.py

"""billing: annual plan prices, the subscription's billing interval, and the pricing banner

Revision ID: cc01ecb22709
Revises: 0a1303e1a66f
Create Date: 2026-12-02 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cc01ecb22709'
down_revision: Union[str, Sequence[str], None] = '0a1303e1a66f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('billing_plans', sa.Column('annual_price_cents', sa.Integer(), nullable=True))
    op.add_column('billing_plans', sa.Column('provider_annual_price_id', sa.String(length=255), nullable=True))
    op.add_column('subscriptions', sa.Column('billing_interval', sa.String(length=16), nullable=True))
    op.add_column('billing_settings', sa.Column('pricing_banner_title', sa.String(length=120), nullable=True))
    op.add_column('billing_settings', sa.Column('pricing_banner_text', sa.Text(), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
