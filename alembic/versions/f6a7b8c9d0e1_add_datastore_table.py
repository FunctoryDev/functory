"""add datastore_entries table for MCP

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2025-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = 'f6a7b8c9d0e1'
down_revision = 'e5f6a7b8c9d0'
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
    indexes = inspector.get_indexes(table_name)
    return any(idx['name'] == index_name for idx in indexes)


def constraint_exists(table_name: str, constraint_name: str) -> bool:
    """Check if a unique constraint exists on a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    constraints = inspector.get_unique_constraints(table_name)
    return any(c['name'] == constraint_name for c in constraints)


def upgrade():
    # Create datastore_entries table for MCP key-value storage (idempotent)
    if not table_exists('datastore_entries'):
        op.create_table(
            'datastore_entries',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id'), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False, index=True),
            sa.Column('namespace', sa.String(255), nullable=False, index=True),
            sa.Column('key', sa.String(255), nullable=False, index=True),
            sa.Column('value', sa.Text, nullable=True),
            sa.Column('content_type', sa.String(100), default='application/json'),
            sa.Column('size_bytes', sa.Integer, default=0),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        )
        print("  -> Created table 'datastore_entries'")
    else:
        print("  -> Table 'datastore_entries' already exists, skipping")

    # Create unique constraint for namespace+key within a tenant (idempotent)
    if table_exists('datastore_entries') and not constraint_exists('datastore_entries', 'uq_datastore_namespace_key'):
        op.create_unique_constraint(
            'uq_datastore_namespace_key',
            'datastore_entries',
            ['tenant_id', 'namespace', 'key']
        )
        print("  -> Created unique constraint 'uq_datastore_namespace_key'")
    else:
        print("  -> Constraint 'uq_datastore_namespace_key' already exists or table missing, skipping")

    # Create composite indexes for efficient queries (idempotent)
    if table_exists('datastore_entries'):
        if not index_exists('datastore_entries', 'ix_datastore_namespace_key'):
            op.create_index(
                'ix_datastore_namespace_key',
                'datastore_entries',
                ['namespace', 'key']
            )
            print("  -> Created index 'ix_datastore_namespace_key'")
        else:
            print("  -> Index 'ix_datastore_namespace_key' already exists, skipping")

        if not index_exists('datastore_entries', 'ix_datastore_user_namespace'):
            op.create_index(
                'ix_datastore_user_namespace',
                'datastore_entries',
                ['user_id', 'namespace']
            )
            print("  -> Created index 'ix_datastore_user_namespace'")
        else:
            print("  -> Index 'ix_datastore_user_namespace' already exists, skipping")

        if not index_exists('datastore_entries', 'ix_datastore_expires'):
            op.create_index(
                'ix_datastore_expires',
                'datastore_entries',
                ['expires_at']
            )
            print("  -> Created index 'ix_datastore_expires'")
        else:
            print("  -> Index 'ix_datastore_expires' already exists, skipping")


def downgrade():
    # Drop indexes (idempotent)
    if table_exists('datastore_entries'):
        if index_exists('datastore_entries', 'ix_datastore_expires'):
            op.drop_index('ix_datastore_expires', table_name='datastore_entries')
            print("  -> Dropped index 'ix_datastore_expires'")

        if index_exists('datastore_entries', 'ix_datastore_user_namespace'):
            op.drop_index('ix_datastore_user_namespace', table_name='datastore_entries')
            print("  -> Dropped index 'ix_datastore_user_namespace'")

        if index_exists('datastore_entries', 'ix_datastore_namespace_key'):
            op.drop_index('ix_datastore_namespace_key', table_name='datastore_entries')
            print("  -> Dropped index 'ix_datastore_namespace_key'")

        # Drop unique constraint
        if constraint_exists('datastore_entries', 'uq_datastore_namespace_key'):
            op.drop_constraint('uq_datastore_namespace_key', 'datastore_entries', type_='unique')
            print("  -> Dropped constraint 'uq_datastore_namespace_key'")

        # Drop table
        op.drop_table('datastore_entries')
        print("  -> Dropped table 'datastore_entries'")
    else:
        print("  -> Table 'datastore_entries' does not exist, nothing to drop")
