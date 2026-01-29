"""add_run_cancellation_fields

Revision ID: e1ba5f5d7741
Revises: 2050e273042d
Create Date: 2025-12-06 09:06:56.731751

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = 'e1ba5f5d7741'
down_revision: Union[str, None] = '2050e273042d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def column_exists(table_name: str, column_name: str) -> bool:
    """Check if a column exists in a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = [col['name'] for col in inspector.get_columns(table_name)]
    return column_name in columns


def index_exists(table_name: str, index_name: str) -> bool:
    """Check if an index exists on a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    indexes = [idx['name'] for idx in inspector.get_indexes(table_name)]
    return index_name in indexes


def upgrade() -> None:
    # Add cancellation fields to runs table (idempotent)
    if not column_exists('runs', 'cluster_job_id'):
        op.add_column('runs', sa.Column('cluster_job_id', sa.String(length=64), nullable=True))

    if not column_exists('runs', 'cancelled_at'):
        op.add_column('runs', sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True))

    if not column_exists('runs', 'cancel_reason'):
        op.add_column('runs', sa.Column('cancel_reason', sa.String(length=100), nullable=True))

    if not index_exists('runs', 'ix_runs_cluster_job_id'):
        op.create_index(op.f('ix_runs_cluster_job_id'), 'runs', ['cluster_job_id'], unique=False)


def downgrade() -> None:
    if index_exists('runs', 'ix_runs_cluster_job_id'):
        op.drop_index(op.f('ix_runs_cluster_job_id'), table_name='runs')

    if column_exists('runs', 'cancel_reason'):
        op.drop_column('runs', 'cancel_reason')

    if column_exists('runs', 'cancelled_at'):
        op.drop_column('runs', 'cancelled_at')

    if column_exists('runs', 'cluster_job_id'):
        op.drop_column('runs', 'cluster_job_id')
