# api/alembic/versions/c3f9a1d6e5b2_org_file_is_public.py

"""org file is_public

Revision ID: c3f9a1d6e5b2
Revises: b8e2d4f7a913
Create Date: 2026-12-09 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c3f9a1d6e5b2'
down_revision: Union[str, Sequence[str], None] = 'b8e2d4f7a913'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column(
        'org_files',
        sa.Column('is_public', sa.Boolean(), nullable=False, server_default=sa.false()),
    )

def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
