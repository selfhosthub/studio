# api/alembic/versions/d4a7e2c9f1b3_worker_admission.py

"""worker admission: drop join tokens, requested queues, resources, pauses

Revision ID: d4a7e2c9f1b3
Revises: c3f9a1d6e5b2
Create Date: 2026-12-24 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'd4a7e2c9f1b3'
down_revision: Union[str, Sequence[str], None] = 'c3f9a1d6e5b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column('worker_enrollments', 'join_token_id')
    op.drop_index('ix_worker_join_tokens_expires', table_name='worker_join_tokens')
    op.drop_table('worker_join_tokens')

    op.add_column(
        'worker_enrollments',
        sa.Column('requested_queues', postgresql.ARRAY(sa.String()), nullable=False, server_default='{}'),
    )
    op.execute("UPDATE worker_enrollments SET requested_queues = queues")
    op.add_column(
        'worker_enrollment_requests',
        sa.Column('requested_queues', postgresql.ARRAY(sa.String()), nullable=False, server_default='{}'),
    )
    op.execute("UPDATE worker_enrollment_requests SET requested_queues = queues")
    op.add_column(
        'worker_enrollment_requests',
        sa.Column('resources', postgresql.JSONB(), nullable=False, server_default='{}'),
    )

    op.create_table(
        'worker_pauses',
        sa.Column('key', sa.String(length=300), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('key'),
    )


def downgrade() -> None:
    raise NotImplementedError('Downgrades are not supported. Redeploy the previous major image.')
