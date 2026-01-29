"""add_saas_tables

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2025-12-09 10:00:00.000000

Adds the SaaS product generation system:
- saas_products: SaaS definitions with branding/template
- saas_functions: Mapping SaaS to underlying Functory functions
- saas_plans: Pricing plans for SaaS products (Stripe-based)
- saas_plan_limits: Per-plan per-function usage limits
- saas_subscriptions: User subscriptions to SaaS plans
- saas_usage: Monthly usage tracking per subscription per function
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def table_exists(table_name: str) -> bool:
    """Check if a table exists."""
    bind = op.get_bind()
    inspector = inspect(bind)
    return table_name in inspector.get_table_names()


def column_exists(table_name: str, column_name: str) -> bool:
    """Check if a column exists in a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    if table_name not in inspector.get_table_names():
        return False
    columns = [col['name'] for col in inspector.get_columns(table_name)]
    return column_name in columns


def index_exists(table_name: str, index_name: str) -> bool:
    """Check if an index exists on a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    if table_name not in inspector.get_table_names():
        return False
    indexes = [idx['name'] for idx in inspector.get_indexes(table_name)]
    return index_name in indexes


def upgrade() -> None:
    """
    Creates the SaaS product system tables.
    """

    # ========================================================================
    # 1. Table saas_products - SaaS product definitions
    # ========================================================================
    if not table_exists('saas_products'):
        op.create_table(
            'saas_products',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column(
                'owner_id',
                sa.String(length=36),
                nullable=False,
                comment='Creator/owner of the SaaS'
            ),
            sa.Column(
                'slug',
                sa.String(length=100),
                nullable=False,
                comment='URL slug: /s/{slug}'
            ),
            sa.Column(
                'name',
                sa.String(length=200),
                nullable=False,
                comment='Display name of the SaaS'
            ),
            sa.Column(
                'description',
                sa.Text(),
                nullable=True,
                comment='Markdown description'
            ),
            sa.Column(
                'branding_json',
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'{}'"),
                comment='Branding config: colors, logo URL, hero image, etc.'
            ),
            sa.Column(
                'gemini_prompt',
                sa.Text(),
                nullable=True,
                comment='Prompt used for Gemini template generation'
            ),
            sa.Column(
                'template_html',
                sa.Text(),
                nullable=True,
                comment='Generated HTML/JS/CSS template (can be large)'
            ),
            sa.Column(
                'is_published',
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
                comment='Whether the SaaS is publicly accessible'
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),
            sa.Column(
                'updated_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(
                ['owner_id'],
                ['users.id'],
                ondelete='CASCADE'
            ),
            sa.UniqueConstraint('slug', name='uq_saas_products_slug'),
        )

        # Indexes
        op.create_index(
            'ix_saas_products_owner_id',
            'saas_products',
            ['owner_id']
        )
        op.create_index(
            'ix_saas_products_slug',
            'saas_products',
            ['slug']
        )
        op.create_index(
            'ix_saas_products_is_published',
            'saas_products',
            ['is_published']
        )

    # ========================================================================
    # 2. Table saas_functions - Mapping SaaS to Functory functions
    # ========================================================================
    if not table_exists('saas_functions'):
        op.create_table(
            'saas_functions',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column(
                'saas_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to saas_products'
            ),
            sa.Column(
                'function_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to functions table'
            ),
            sa.Column(
                'alias',
                sa.String(length=100),
                nullable=True,
                comment='Optional alias for the function in SaaS context'
            ),
            sa.Column(
                'is_dynamic',
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
                comment='Whether this function is dynamically invoked'
            ),
            sa.Column(
                'display_order',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
                comment='Order for displaying functions'
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(
                ['saas_id'],
                ['saas_products.id'],
                ondelete='CASCADE'
            ),
            sa.ForeignKeyConstraint(
                ['function_id'],
                ['functions.id'],
                ondelete='CASCADE'
            ),
            sa.UniqueConstraint('saas_id', 'function_id', name='uq_saas_function'),
        )

        # Indexes
        op.create_index(
            'ix_saas_functions_saas_id',
            'saas_functions',
            ['saas_id']
        )
        op.create_index(
            'ix_saas_functions_function_id',
            'saas_functions',
            ['function_id']
        )

    # ========================================================================
    # 3. Table saas_plans - Pricing plans for SaaS products
    # ========================================================================
    if not table_exists('saas_plans'):
        op.create_table(
            'saas_plans',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column(
                'saas_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to saas_products'
            ),
            sa.Column(
                'name',
                sa.String(length=100),
                nullable=False,
                comment='Plan name: Free, Starter, Pro, etc.'
            ),
            sa.Column(
                'description',
                sa.Text(),
                nullable=True,
                comment='Plan description'
            ),
            sa.Column(
                'price_monthly_cents',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
                comment='Monthly price in cents (0 for free tier)'
            ),
            sa.Column(
                'stripe_product_id',
                sa.String(length=100),
                nullable=True,
                comment='Stripe Product ID'
            ),
            sa.Column(
                'stripe_price_id',
                sa.String(length=100),
                nullable=True,
                comment='Stripe Price ID for monthly subscription'
            ),
            sa.Column(
                'is_default',
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
                comment='Default plan for new users'
            ),
            sa.Column(
                'is_active',
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
                comment='Whether plan is currently available'
            ),
            sa.Column(
                'display_order',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
                comment='Order for displaying plans'
            ),
            sa.Column(
                'features_json',
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'[]'"),
                comment='List of feature descriptions for display'
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),
            sa.Column(
                'updated_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(
                ['saas_id'],
                ['saas_products.id'],
                ondelete='CASCADE'
            ),
            sa.CheckConstraint(
                'price_monthly_cents >= 0',
                name='ck_saas_plans_price_nonneg'
            ),
        )

        # Indexes
        op.create_index(
            'ix_saas_plans_saas_id',
            'saas_plans',
            ['saas_id']
        )
        op.create_index(
            'ix_saas_plans_stripe_price_id',
            'saas_plans',
            ['stripe_price_id']
        )

    # ========================================================================
    # 4. Table saas_plan_limits - Per-plan per-function usage limits
    # ========================================================================
    if not table_exists('saas_plan_limits'):
        op.create_table(
            'saas_plan_limits',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column(
                'plan_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to saas_plans'
            ),
            sa.Column(
                'function_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to functions table'
            ),
            sa.Column(
                'max_calls_per_month',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("100"),
                comment='Maximum calls allowed per month (-1 for unlimited)'
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(
                ['plan_id'],
                ['saas_plans.id'],
                ondelete='CASCADE'
            ),
            sa.ForeignKeyConstraint(
                ['function_id'],
                ['functions.id'],
                ondelete='CASCADE'
            ),
            sa.UniqueConstraint('plan_id', 'function_id', name='uq_saas_plan_function_limit'),
        )

        # Indexes
        op.create_index(
            'ix_saas_plan_limits_plan_id',
            'saas_plan_limits',
            ['plan_id']
        )

    # ========================================================================
    # 5. Table saas_subscriptions - User subscriptions to SaaS plans
    # ========================================================================
    if not table_exists('saas_subscriptions'):
        op.create_table(
            'saas_subscriptions',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column(
                'user_id',
                sa.String(length=36),
                nullable=False,
                comment='Subscribed user'
            ),
            sa.Column(
                'saas_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to saas_products'
            ),
            sa.Column(
                'plan_id',
                sa.String(length=36),
                nullable=False,
                comment='Current plan'
            ),
            sa.Column(
                'stripe_customer_id',
                sa.String(length=100),
                nullable=True,
                comment='Stripe Customer ID'
            ),
            sa.Column(
                'stripe_subscription_id',
                sa.String(length=100),
                nullable=True,
                comment='Stripe Subscription ID'
            ),
            sa.Column(
                'status',
                sa.String(length=50),
                nullable=False,
                server_default=sa.text("'active'"),
                comment='Subscription status: active, canceled, past_due, etc.'
            ),
            sa.Column(
                'current_period_start',
                sa.DateTime(timezone=True),
                nullable=True,
                comment='Current billing period start'
            ),
            sa.Column(
                'current_period_end',
                sa.DateTime(timezone=True),
                nullable=True,
                comment='Current billing period end'
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),
            sa.Column(
                'updated_at',
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())")
            ),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(
                ['user_id'],
                ['users.id'],
                ondelete='CASCADE'
            ),
            sa.ForeignKeyConstraint(
                ['saas_id'],
                ['saas_products.id'],
                ondelete='CASCADE'
            ),
            sa.ForeignKeyConstraint(
                ['plan_id'],
                ['saas_plans.id'],
                ondelete='SET NULL'
            ),
            sa.UniqueConstraint('user_id', 'saas_id', name='uq_user_saas_subscription'),
        )

        # Indexes
        op.create_index(
            'ix_saas_subscriptions_user_id',
            'saas_subscriptions',
            ['user_id']
        )
        op.create_index(
            'ix_saas_subscriptions_saas_id',
            'saas_subscriptions',
            ['saas_id']
        )
        op.create_index(
            'ix_saas_subscriptions_stripe_subscription_id',
            'saas_subscriptions',
            ['stripe_subscription_id']
        )
        op.create_index(
            'ix_saas_subscriptions_status',
            'saas_subscriptions',
            ['status']
        )

    # ========================================================================
    # 6. Table saas_usage - Monthly usage tracking per subscription per function
    # ========================================================================
    if not table_exists('saas_usage'):
        op.create_table(
            'saas_usage',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column(
                'subscription_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to saas_subscriptions'
            ),
            sa.Column(
                'function_id',
                sa.String(length=36),
                nullable=False,
                comment='Reference to functions table'
            ),
            sa.Column(
                'period_year',
                sa.Integer(),
                nullable=False,
                comment='Year of the usage period'
            ),
            sa.Column(
                'period_month',
                sa.Integer(),
                nullable=False,
                comment='Month of the usage period (1-12)'
            ),
            sa.Column(
                'call_count',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
                comment='Number of calls made this period'
            ),
            sa.Column(
                'last_call_at',
                sa.DateTime(timezone=True),
                nullable=True,
                comment='Timestamp of last call'
            ),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(
                ['subscription_id'],
                ['saas_subscriptions.id'],
                ondelete='CASCADE'
            ),
            sa.ForeignKeyConstraint(
                ['function_id'],
                ['functions.id'],
                ondelete='CASCADE'
            ),
            sa.UniqueConstraint(
                'subscription_id', 'function_id', 'period_year', 'period_month',
                name='uq_saas_usage_period'
            ),
            sa.CheckConstraint('call_count >= 0', name='ck_saas_usage_count_nonneg'),
            sa.CheckConstraint('period_month >= 1 AND period_month <= 12', name='ck_saas_usage_month_valid'),
        )

        # Indexes
        op.create_index(
            'ix_saas_usage_subscription_id',
            'saas_usage',
            ['subscription_id']
        )
        op.create_index(
            'ix_saas_usage_period',
            'saas_usage',
            ['period_year', 'period_month']
        )


def downgrade() -> None:
    """
    Drops the SaaS product system tables.
    """

    # Drop tables in reverse order (respecting foreign keys)
    if table_exists('saas_usage'):
        if index_exists('saas_usage', 'ix_saas_usage_period'):
            op.drop_index('ix_saas_usage_period', table_name='saas_usage')
        if index_exists('saas_usage', 'ix_saas_usage_subscription_id'):
            op.drop_index('ix_saas_usage_subscription_id', table_name='saas_usage')
        op.drop_table('saas_usage')

    if table_exists('saas_subscriptions'):
        if index_exists('saas_subscriptions', 'ix_saas_subscriptions_status'):
            op.drop_index('ix_saas_subscriptions_status', table_name='saas_subscriptions')
        if index_exists('saas_subscriptions', 'ix_saas_subscriptions_stripe_subscription_id'):
            op.drop_index('ix_saas_subscriptions_stripe_subscription_id', table_name='saas_subscriptions')
        if index_exists('saas_subscriptions', 'ix_saas_subscriptions_saas_id'):
            op.drop_index('ix_saas_subscriptions_saas_id', table_name='saas_subscriptions')
        if index_exists('saas_subscriptions', 'ix_saas_subscriptions_user_id'):
            op.drop_index('ix_saas_subscriptions_user_id', table_name='saas_subscriptions')
        op.drop_table('saas_subscriptions')

    if table_exists('saas_plan_limits'):
        if index_exists('saas_plan_limits', 'ix_saas_plan_limits_plan_id'):
            op.drop_index('ix_saas_plan_limits_plan_id', table_name='saas_plan_limits')
        op.drop_table('saas_plan_limits')

    if table_exists('saas_plans'):
        if index_exists('saas_plans', 'ix_saas_plans_stripe_price_id'):
            op.drop_index('ix_saas_plans_stripe_price_id', table_name='saas_plans')
        if index_exists('saas_plans', 'ix_saas_plans_saas_id'):
            op.drop_index('ix_saas_plans_saas_id', table_name='saas_plans')
        op.drop_table('saas_plans')

    if table_exists('saas_functions'):
        if index_exists('saas_functions', 'ix_saas_functions_function_id'):
            op.drop_index('ix_saas_functions_function_id', table_name='saas_functions')
        if index_exists('saas_functions', 'ix_saas_functions_saas_id'):
            op.drop_index('ix_saas_functions_saas_id', table_name='saas_functions')
        op.drop_table('saas_functions')

    if table_exists('saas_products'):
        if index_exists('saas_products', 'ix_saas_products_is_published'):
            op.drop_index('ix_saas_products_is_published', table_name='saas_products')
        if index_exists('saas_products', 'ix_saas_products_slug'):
            op.drop_index('ix_saas_products_slug', table_name='saas_products')
        if index_exists('saas_products', 'ix_saas_products_owner_id'):
            op.drop_index('ix_saas_products_owner_id', table_name='saas_products')
        op.drop_table('saas_products')
