"""timestamps not null on the email, token and run credit tables

Revision ID: c9e4b7a2f5d1
Revises: d3a8c6f2b1e5
Create Date: 2026-12-06 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'c9e4b7a2f5d1'
down_revision: Union[str, Sequence[str], None] = 'd3a8c6f2b1e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = [
    ('account_tokens', 'created_at'),
    ('email_preferences', 'created_at'),
    ('email_preferences', 'updated_at'),
    ('email_settings', 'created_at'),
    ('email_settings', 'updated_at'),
    ('outbound_emails', 'created_at'),
    ('outbound_emails', 'updated_at'),
    ('run_credits', 'created_at'),
]


def upgrade() -> None:
    for table, column in COLUMNS:
        op.execute(f'UPDATE {table} SET {column} = now() WHERE {column} IS NULL')
        op.alter_column(table, column, nullable=False)


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
