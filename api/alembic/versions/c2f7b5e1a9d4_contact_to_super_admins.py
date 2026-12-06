"""contact form to super admins, per-message reply-to

Revision ID: c2f7b5e1a9d4
Revises: b9e4a2d7f3c1
Create Date: 2026-12-05 21:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'c2f7b5e1a9d4'
down_revision: Union[str, Sequence[str], None] = 'b9e4a2d7f3c1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('email_settings', sa.Column('contact_to_super_admins', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('outbound_emails', sa.Column('reply_to', sa.String(255), nullable=True))


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
