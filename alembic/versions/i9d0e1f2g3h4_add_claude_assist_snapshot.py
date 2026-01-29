"""add claude_assist_snapshot table

Revision ID: i9d0e1f2g3h4
Revises: h8c9d0e1f2g3
Create Date: 2025-12-15 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = 'i9d0e1f2g3h4'
down_revision = 'h8c9d0e1f2g3'
branch_labels = None
depends_on = None


def table_exists(table_name: str) -> bool:
    """Check if a table exists in the database."""
    bind = op.get_bind()
    inspector = inspect(bind)
    return table_name in inspector.get_table_names()


def index_exists(table_name: str, index_name: str) -> bool:
    """Check if an index exists on a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    try:
        indexes = inspector.get_indexes(table_name)
        return any(idx['name'] == index_name for idx in indexes)
    except Exception:
        return False


def upgrade():
    # =========================================================================
    # Table: claude_assist_snapshot
    # =========================================================================
    if not table_exists('claude_assist_snapshot'):
        op.create_table(
            'claude_assist_snapshot',
            sa.Column('id', sa.String(36), primary_key=True),
            # Project and user
            sa.Column('project_id', sa.String(64), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), nullable=False, index=True),
            # Prompt that was given to Claude
            sa.Column('prompt', sa.Text, nullable=False),
            # File snapshots (JSONB for PostgreSQL, JSON fallback)
            sa.Column('files_before', sa.JSON, nullable=False, server_default='{}'),
            sa.Column('files_after', sa.JSON, nullable=True),
            # Status tracking
            sa.Column('status', sa.String(20), default='pending', nullable=False, index=True),
            # Claude output and changes summary
            sa.Column('claude_output', sa.Text, nullable=True),
            sa.Column('changes_summary', sa.JSON, nullable=True),
            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        )
        print("  -> Created table 'claude_assist_snapshot'")
    else:
        print("  -> Table 'claude_assist_snapshot' already exists, skipping")

    # Index on project_id + created_at for listing snapshots
    if table_exists('claude_assist_snapshot') and not index_exists('claude_assist_snapshot', 'ix_claude_assist_project_created'):
        op.create_index(
            'ix_claude_assist_project_created',
            'claude_assist_snapshot',
            ['project_id', 'created_at']
        )
        print("  -> Created index 'ix_claude_assist_project_created'")

    # Index on user_id + created_at for user's snapshot history
    if table_exists('claude_assist_snapshot') and not index_exists('claude_assist_snapshot', 'ix_claude_assist_user_created'):
        op.create_index(
            'ix_claude_assist_user_created',
            'claude_assist_snapshot',
            ['user_id', 'created_at']
        )
        print("  -> Created index 'ix_claude_assist_user_created'")


def downgrade():
    # =========================================================================
    # Drop claude_assist_snapshot
    # =========================================================================
    if table_exists('claude_assist_snapshot'):
        if index_exists('claude_assist_snapshot', 'ix_claude_assist_user_created'):
            op.drop_index('ix_claude_assist_user_created', table_name='claude_assist_snapshot')
            print("  -> Dropped index 'ix_claude_assist_user_created'")

        if index_exists('claude_assist_snapshot', 'ix_claude_assist_project_created'):
            op.drop_index('ix_claude_assist_project_created', table_name='claude_assist_snapshot')
            print("  -> Dropped index 'ix_claude_assist_project_created'")

        op.drop_table('claude_assist_snapshot')
        print("  -> Dropped table 'claude_assist_snapshot'")
