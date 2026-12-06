"""notification email: preferences, digest schedule, unsubscribe

Revision ID: a8d3f1c6e2b9
Revises: f6c2e9b4d1a7
Create Date: 2026-12-05 17:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = 'a8d3f1c6e2b9'
down_revision: Union[str, Sequence[str], None] = 'f6c2e9b4d1a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('notifications', sa.Column('email_handled_at', sa.TIMESTAMP(timezone=True), nullable=True))
    # Notifications from before email existed are never mailed
    op.execute("UPDATE notifications SET email_handled_at = created_at WHERE email_handled_at IS NULL")
    op.create_index(
        'ix_notifications_email_pending', 'notifications', ['created_at'],
        postgresql_where=sa.text('email_handled_at IS NULL'),
    )
    op.add_column('email_settings', sa.Column('digest_weekday', sa.Integer(), nullable=False, server_default=sa.text('0')))
    op.add_column('email_settings', sa.Column('digest_hour', sa.Integer(), nullable=False, server_default=sa.text('9')))
    op.add_column('outbound_emails', sa.Column('unsubscribe_url', sa.String(1024), nullable=True))
    op.create_table(
        'email_preferences',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('modes', postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('unsubscribed', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('digest_sent_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=True),
    )


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
