"""add ghost accounts system

Revision ID: j0e1f2g3h4i5
Revises: i9d0e1f2g3h4
Create Date: 2025-12-16 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = 'j0e1f2g3h4i5'
down_revision = 'i9d0e1f2g3h4'
branch_labels = None
depends_on = None


def table_exists(table_name: str) -> bool:
    """Check if a table exists in the database."""
    bind = op.get_bind()
    inspector = inspect(bind)
    return table_name in inspector.get_table_names()


def column_exists(table_name: str, column_name: str) -> bool:
    """Check if a column exists in a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    try:
        columns = [col['name'] for col in inspector.get_columns(table_name)]
        return column_name in columns
    except Exception:
        return False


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
    # 1. Add is_ghost column to users table
    # =========================================================================
    if not column_exists('users', 'is_ghost'):
        op.add_column('users', sa.Column('is_ghost', sa.Boolean(), nullable=False, server_default='false'))
        print("  -> Added column 'is_ghost' to 'users' table")
    else:
        print("  -> Column 'is_ghost' already exists in 'users' table, skipping")

    # Index on is_ghost for filtering ghost accounts
    if not index_exists('users', 'ix_users_is_ghost'):
        op.create_index('ix_users_is_ghost', 'users', ['is_ghost'])
        print("  -> Created index 'ix_users_is_ghost'")

    # =========================================================================
    # 2. Table: ghost_account_meta
    # =========================================================================
    if not table_exists('ghost_account_meta'):
        op.create_table(
            'ghost_account_meta',
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
            # Persona
            sa.Column('persona_name', sa.String(120), nullable=True),
            sa.Column('persona_bio', sa.Text, nullable=True),
            sa.Column('persona_avatar_url', sa.String(500), nullable=True),
            # Automation config
            sa.Column('automation_enabled', sa.Boolean(), nullable=False, server_default='true'),
            sa.Column('enabled_actions', sa.JSON, nullable=False, server_default='[]'),
            sa.Column('max_actions_per_day', sa.Integer(), nullable=False, server_default='10'),
            sa.Column('actions_today', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('last_action_reset', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            # Stats
            sa.Column('total_actions_performed', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('last_action_at', sa.DateTime(timezone=True), nullable=True),
            # Extra
            sa.Column('extra_config', sa.JSON, nullable=False, server_default='{}'),
            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        print("  -> Created table 'ghost_account_meta'")
    else:
        print("  -> Table 'ghost_account_meta' already exists, skipping")

    # =========================================================================
    # 3. Table: ghost_automations
    # =========================================================================
    if not table_exists('ghost_automations'):
        op.create_table(
            'ghost_automations',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('action_type', sa.String(50), nullable=False, index=True),
            sa.Column('name', sa.String(120), nullable=False),
            sa.Column('description', sa.Text, nullable=True),
            sa.Column('config', sa.JSON, nullable=False, server_default='{}'),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true', index=True),
            sa.Column('frequency_minutes', sa.Integer(), nullable=False, server_default='60'),
            sa.Column('ghost_count', sa.Integer(), nullable=False, server_default='1'),
            sa.Column('randomize_delay_minutes', sa.Integer(), nullable=False, server_default='15'),
            sa.Column('next_run_at', sa.DateTime(timezone=True), nullable=True, index=True),
            sa.Column('last_run_at', sa.DateTime(timezone=True), nullable=True),
            # Stats
            sa.Column('total_runs', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('successful_runs', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('failed_runs', sa.Integer(), nullable=False, server_default='0'),
            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        print("  -> Created table 'ghost_automations'")
    else:
        print("  -> Table 'ghost_automations' already exists, skipping")

    # =========================================================================
    # 4. Table: ghost_automation_logs
    # =========================================================================
    if not table_exists('ghost_automation_logs'):
        op.create_table(
            'ghost_automation_logs',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('ghost_user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('automation_id', sa.String(36), sa.ForeignKey('ghost_automations.id', ondelete='SET NULL'), nullable=True, index=True),
            sa.Column('action_type', sa.String(50), nullable=False, index=True),
            sa.Column('action_details', sa.JSON, nullable=False, server_default='{}'),
            sa.Column('status', sa.String(20), nullable=False, server_default="'pending'", index=True),
            sa.Column('error_message', sa.Text, nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), index=True),
        )
        print("  -> Created table 'ghost_automation_logs'")
    else:
        print("  -> Table 'ghost_automation_logs' already exists, skipping")

    # Composite index for querying logs by ghost user and time
    if table_exists('ghost_automation_logs') and not index_exists('ghost_automation_logs', 'ix_ghost_logs_user_created'):
        op.create_index(
            'ix_ghost_logs_user_created',
            'ghost_automation_logs',
            ['ghost_user_id', 'created_at']
        )
        print("  -> Created index 'ix_ghost_logs_user_created'")


def downgrade():
    # =========================================================================
    # Drop ghost_automation_logs
    # =========================================================================
    if table_exists('ghost_automation_logs'):
        if index_exists('ghost_automation_logs', 'ix_ghost_logs_user_created'):
            op.drop_index('ix_ghost_logs_user_created', table_name='ghost_automation_logs')
            print("  -> Dropped index 'ix_ghost_logs_user_created'")
        op.drop_table('ghost_automation_logs')
        print("  -> Dropped table 'ghost_automation_logs'")

    # =========================================================================
    # Drop ghost_automations
    # =========================================================================
    if table_exists('ghost_automations'):
        op.drop_table('ghost_automations')
        print("  -> Dropped table 'ghost_automations'")

    # =========================================================================
    # Drop ghost_account_meta
    # =========================================================================
    if table_exists('ghost_account_meta'):
        op.drop_table('ghost_account_meta')
        print("  -> Dropped table 'ghost_account_meta'")

    # =========================================================================
    # Remove is_ghost column from users
    # =========================================================================
    if column_exists('users', 'is_ghost'):
        if index_exists('users', 'ix_users_is_ghost'):
            op.drop_index('ix_users_is_ghost', table_name='users')
            print("  -> Dropped index 'ix_users_is_ghost'")
        op.drop_column('users', 'is_ghost')
        print("  -> Dropped column 'is_ghost' from 'users' table")
