"""add model_caching_settings and model_caching_usage tables

Revision ID: g7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2025-12-11 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = 'g7b8c9d0e1f2'
down_revision = 'f6a7b8c9d0e1'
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


def constraint_exists(table_name: str, constraint_name: str) -> bool:
    """Check if a unique constraint exists on a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    try:
        constraints = inspector.get_unique_constraints(table_name)
        return any(c['name'] == constraint_name for c in constraints)
    except Exception:
        return False


def upgrade():
    # =========================================================================
    # Table: model_caching_settings
    # =========================================================================
    if not table_exists('model_caching_settings'):
        op.create_table(
            'model_caching_settings',
            sa.Column('id', sa.String(36), primary_key=True),
            # Ownership
            sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
            # Project identifier
            sa.Column('project_id', sa.String(64), nullable=False, index=True),
            # Configuration
            sa.Column('enabled', sa.Boolean, default=False, nullable=False),
            sa.Column('status', sa.String(20), default='inactive', nullable=False, index=True),
            sa.Column('status_message', sa.Text, nullable=True),
            # Detected models
            sa.Column('detected_models', sa.JSON, default=[], nullable=False, server_default='[]'),
            sa.Column('estimated_size_gb', sa.Numeric(10, 2), default=0, nullable=False),
            # Modal volume info
            sa.Column('modal_volume_name', sa.String(128), nullable=True),
            sa.Column('modal_volume_id', sa.String(64), nullable=True),
            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('enabled_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('disabled_at', sa.DateTime(timezone=True), nullable=True),
        )
        print("  -> Created table 'model_caching_settings'")
    else:
        print("  -> Table 'model_caching_settings' already exists, skipping")

    # Unique constraint: one settings per user+project
    if table_exists('model_caching_settings') and not constraint_exists('model_caching_settings', 'uq_model_caching_user_project'):
        op.create_unique_constraint(
            'uq_model_caching_user_project',
            'model_caching_settings',
            ['user_id', 'project_id']
        )
        print("  -> Created unique constraint 'uq_model_caching_user_project'")

    # Index on tenant
    if table_exists('model_caching_settings') and not index_exists('model_caching_settings', 'ix_model_caching_settings_tenant'):
        op.create_index(
            'ix_model_caching_settings_tenant',
            'model_caching_settings',
            ['tenant_id']
        )
        print("  -> Created index 'ix_model_caching_settings_tenant'")

    # =========================================================================
    # Table: model_caching_usage
    # =========================================================================
    if not table_exists('model_caching_usage'):
        op.create_table(
            'model_caching_usage',
            sa.Column('id', sa.String(36), primary_key=True),
            # Link to settings
            sa.Column('settings_id', sa.String(36), sa.ForeignKey('model_caching_settings.id', ondelete='CASCADE'), nullable=False, index=True),
            # Ownership for direct queries
            sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
            # Billing period
            sa.Column('billing_month', sa.DateTime(timezone=True), nullable=False, index=True),
            # Usage
            sa.Column('total_gb_cached', sa.Numeric(10, 2), default=0, nullable=False),
            sa.Column('billable_gb', sa.Numeric(10, 2), default=0, nullable=False),
            sa.Column('cost_usd', sa.Numeric(10, 4), default=0, nullable=False),
            # Billing flags
            sa.Column('is_billed', sa.Boolean, default=False, nullable=False),
            sa.Column('stripe_invoice_id', sa.String(64), nullable=True),
            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        print("  -> Created table 'model_caching_usage'")
    else:
        print("  -> Table 'model_caching_usage' already exists, skipping")

    # Unique constraint: one usage entry per settings+month
    if table_exists('model_caching_usage') and not constraint_exists('model_caching_usage', 'uq_model_caching_usage_settings_month'):
        op.create_unique_constraint(
            'uq_model_caching_usage_settings_month',
            'model_caching_usage',
            ['settings_id', 'billing_month']
        )
        print("  -> Created unique constraint 'uq_model_caching_usage_settings_month'")

    # Index for billing queries
    if table_exists('model_caching_usage') and not index_exists('model_caching_usage', 'ix_model_caching_usage_billing'):
        op.create_index(
            'ix_model_caching_usage_billing',
            'model_caching_usage',
            ['billing_month', 'is_billed']
        )
        print("  -> Created index 'ix_model_caching_usage_billing'")


def downgrade():
    # =========================================================================
    # Drop model_caching_usage first (FK dependency)
    # =========================================================================
    if table_exists('model_caching_usage'):
        if index_exists('model_caching_usage', 'ix_model_caching_usage_billing'):
            op.drop_index('ix_model_caching_usage_billing', table_name='model_caching_usage')
            print("  -> Dropped index 'ix_model_caching_usage_billing'")

        if constraint_exists('model_caching_usage', 'uq_model_caching_usage_settings_month'):
            op.drop_constraint('uq_model_caching_usage_settings_month', 'model_caching_usage', type_='unique')
            print("  -> Dropped constraint 'uq_model_caching_usage_settings_month'")

        op.drop_table('model_caching_usage')
        print("  -> Dropped table 'model_caching_usage'")

    # =========================================================================
    # Drop model_caching_settings
    # =========================================================================
    if table_exists('model_caching_settings'):
        if index_exists('model_caching_settings', 'ix_model_caching_settings_tenant'):
            op.drop_index('ix_model_caching_settings_tenant', table_name='model_caching_settings')
            print("  -> Dropped index 'ix_model_caching_settings_tenant'")

        if constraint_exists('model_caching_settings', 'uq_model_caching_user_project'):
            op.drop_constraint('uq_model_caching_user_project', 'model_caching_settings', type_='unique')
            print("  -> Dropped constraint 'uq_model_caching_user_project'")

        op.drop_table('model_caching_settings')
        print("  -> Dropped table 'model_caching_settings'")
