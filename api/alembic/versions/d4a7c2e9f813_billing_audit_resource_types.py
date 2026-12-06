"""billing audit resource types

Revision ID: d4a7c2e9f813
Revises: c3e8f15a7b42
Create Date: 2026-12-03 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'd4a7c2e9f813'
down_revision: Union[str, Sequence[str], None] = 'c3e8f15a7b42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_TYPES = ('BILLING_SETTINGS', 'BILLING_PLAN', 'SUBSCRIPTION', 'QUOTA')


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for value in NEW_TYPES:
            op.execute(f"ALTER TYPE resourcetype ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
