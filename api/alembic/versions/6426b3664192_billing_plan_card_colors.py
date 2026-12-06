# api/alembic/versions/6426b3664192_billing_plan_card_colors.py

"""billing: a plan card's text, button and button text colors

Revision ID: 6426b3664192
Revises: ac988d883475
Create Date: 2026-12-02 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6426b3664192'
down_revision: Union[str, Sequence[str], None] = 'ac988d883475'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('billing_plans', sa.Column('color_text', sa.String(length=7), nullable=True))
    op.add_column('billing_plans', sa.Column('color_button', sa.String(length=7), nullable=True))
    op.add_column('billing_plans', sa.Column('color_button_text', sa.String(length=7), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
