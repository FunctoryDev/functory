"""add_ai_usage_tracking

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2025-12-07 12:00:00.000000

Ajoute le système de tracking d'utilisation IA:
- ai_usage_logs: Log de chaque appel IA (OpenAI, Anthropic, etc.)
- ai_usage_limits: Limites configurables par scope
- ai_usage_alerts: Alertes quand les seuils sont atteints
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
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


def constraint_exists(table_name: str, constraint_name: str) -> bool:
    """Check if a constraint exists on a table."""
    bind = op.get_bind()
    inspector = inspect(bind)
    if table_name not in inspector.get_table_names():
        return False
    constraints = inspector.get_check_constraints(table_name)
    return any(c.get('name') == constraint_name for c in constraints)


def upgrade() -> None:
    """
    Crée le système de tracking d'utilisation IA.
    """

    # ========================================================================
    # 1. Table ai_usage_logs - Log de chaque appel IA
    # ========================================================================
    if not table_exists('ai_usage_logs'):
        op.create_table(
            'ai_usage_logs',
            sa.Column('id', sa.String(length=36), nullable=False),

            # Contexte
            sa.Column('tenant_id', sa.String(length=36), nullable=False),
            sa.Column('user_id', sa.String(length=36), nullable=True),
            sa.Column('function_id', sa.String(length=36), nullable=True),
            sa.Column('run_id', sa.String(length=36), nullable=True),

            # Feature interne
            sa.Column('feature_key', sa.String(length=64), nullable=False),

            # Provider et modèle
            sa.Column('provider', sa.String(length=32), nullable=False),
            sa.Column('model', sa.String(length=64), nullable=False),

            # Métriques
            sa.Column('tokens_input', sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column('tokens_output', sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column('tokens_total', sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column('cost_usd', sa.Numeric(12, 8), nullable=False, server_default=sa.text("0")),
            sa.Column('latency_ms', sa.Integer(), nullable=True),

            # Statut
            sa.Column('status', sa.String(length=16), nullable=False, server_default=sa.text("'success'")),
            sa.Column('error_message', sa.String(length=500), nullable=True),

            # Métadonnées
            sa.Column('metadata_json', sa.JSON(), nullable=False, server_default=sa.text("'{}'")),

            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text("timezone('utc', now())")),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
            sa.ForeignKeyConstraint(['function_id'], ['functions.id'], ondelete='SET NULL'),
            sa.ForeignKeyConstraint(['run_id'], ['runs.id'], ondelete='SET NULL'),
        )

        # Index simples
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_tenant_id'):
            op.create_index('ix_ai_usage_logs_tenant_id', 'ai_usage_logs', ['tenant_id'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_user_id'):
            op.create_index('ix_ai_usage_logs_user_id', 'ai_usage_logs', ['user_id'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_function_id'):
            op.create_index('ix_ai_usage_logs_function_id', 'ai_usage_logs', ['function_id'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_run_id'):
            op.create_index('ix_ai_usage_logs_run_id', 'ai_usage_logs', ['run_id'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_feature_key'):
            op.create_index('ix_ai_usage_logs_feature_key', 'ai_usage_logs', ['feature_key'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_provider'):
            op.create_index('ix_ai_usage_logs_provider', 'ai_usage_logs', ['provider'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_model'):
            op.create_index('ix_ai_usage_logs_model', 'ai_usage_logs', ['model'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_status'):
            op.create_index('ix_ai_usage_logs_status', 'ai_usage_logs', ['status'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_logs_created_at'):
            op.create_index('ix_ai_usage_logs_created_at', 'ai_usage_logs', ['created_at'])

        # Index composites
        if not index_exists('ai_usage_logs', 'ix_ai_usage_user_created'):
            op.create_index('ix_ai_usage_user_created', 'ai_usage_logs', ['user_id', 'created_at'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_feature_created'):
            op.create_index('ix_ai_usage_feature_created', 'ai_usage_logs', ['feature_key', 'created_at'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_provider_model'):
            op.create_index('ix_ai_usage_provider_model', 'ai_usage_logs', ['provider', 'model'])
        if not index_exists('ai_usage_logs', 'ix_ai_usage_tenant_feature_created'):
            op.create_index('ix_ai_usage_tenant_feature_created', 'ai_usage_logs', ['tenant_id', 'feature_key', 'created_at'])

    # ========================================================================
    # 2. Table ai_usage_limits - Limites configurables
    # ========================================================================
    if not table_exists('ai_usage_limits'):
        op.create_table(
            'ai_usage_limits',
            sa.Column('id', sa.String(length=36), nullable=False),

            # Scope
            sa.Column('scope', sa.String(length=16), nullable=False),
            sa.Column('tenant_id', sa.String(length=36), nullable=True),
            sa.Column('user_id', sa.String(length=36), nullable=True),
            sa.Column('feature_key', sa.String(length=64), nullable=True),

            # Type et période
            sa.Column('limit_type', sa.String(length=24), nullable=False),
            sa.Column('period', sa.String(length=16), nullable=False),
            sa.Column('limit_value', sa.Numeric(18, 6), nullable=False),

            # Configuration
            sa.Column('alert_threshold_pct', sa.Integer(), nullable=False, server_default=sa.text("80")),
            sa.Column('action_on_limit', sa.String(length=16), nullable=False, server_default=sa.text("'block'")),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column('description', sa.String(length=200), nullable=True),

            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text("timezone('utc', now())")),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text("timezone('utc', now())")),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.CheckConstraint("scope IN ('global', 'tenant', 'user', 'feature')", name='ck_ai_limit_scope'),
            sa.CheckConstraint("limit_type IN ('requests', 'tokens', 'cost_usd')", name='ck_ai_limit_type'),
            sa.CheckConstraint("period IN ('minute', 'hour', 'day', 'week', 'month', 'lifetime')", name='ck_ai_limit_period'),
            sa.CheckConstraint("action_on_limit IN ('block', 'warn', 'log')", name='ck_ai_limit_action'),
            sa.CheckConstraint("alert_threshold_pct >= 0 AND alert_threshold_pct <= 100", name='ck_ai_limit_threshold'),
            sa.CheckConstraint("limit_value >= 0", name='ck_ai_limit_value_positive'),
        )

        # Index
        if not index_exists('ai_usage_limits', 'ix_ai_usage_limits_scope'):
            op.create_index('ix_ai_usage_limits_scope', 'ai_usage_limits', ['scope'])
        if not index_exists('ai_usage_limits', 'ix_ai_usage_limits_tenant_id'):
            op.create_index('ix_ai_usage_limits_tenant_id', 'ai_usage_limits', ['tenant_id'])
        if not index_exists('ai_usage_limits', 'ix_ai_usage_limits_user_id'):
            op.create_index('ix_ai_usage_limits_user_id', 'ai_usage_limits', ['user_id'])
        if not index_exists('ai_usage_limits', 'ix_ai_usage_limits_feature_key'):
            op.create_index('ix_ai_usage_limits_feature_key', 'ai_usage_limits', ['feature_key'])
        if not index_exists('ai_usage_limits', 'ix_ai_usage_limits_limit_type'):
            op.create_index('ix_ai_usage_limits_limit_type', 'ai_usage_limits', ['limit_type'])
        if not index_exists('ai_usage_limits', 'ix_ai_usage_limits_is_active'):
            op.create_index('ix_ai_usage_limits_is_active', 'ai_usage_limits', ['is_active'])

        # Index composites
        if not index_exists('ai_usage_limits', 'ix_ai_limit_scope_active'):
            op.create_index('ix_ai_limit_scope_active', 'ai_usage_limits', ['scope', 'is_active'])
        if not index_exists('ai_usage_limits', 'ix_ai_limit_user_active'):
            op.create_index('ix_ai_limit_user_active', 'ai_usage_limits', ['user_id', 'is_active'])
        if not index_exists('ai_usage_limits', 'ix_ai_limit_feature_active'):
            op.create_index('ix_ai_limit_feature_active', 'ai_usage_limits', ['feature_key', 'is_active'])

    # ========================================================================
    # 3. Table ai_usage_alerts - Alertes
    # ========================================================================
    if not table_exists('ai_usage_alerts'):
        op.create_table(
            'ai_usage_alerts',
            sa.Column('id', sa.String(length=36), nullable=False),

            # Référence
            sa.Column('limit_id', sa.String(length=36), nullable=False),

            # Contexte
            sa.Column('tenant_id', sa.String(length=36), nullable=True),
            sa.Column('user_id', sa.String(length=36), nullable=True),
            sa.Column('feature_key', sa.String(length=64), nullable=True),

            # Type et sévérité
            sa.Column('alert_type', sa.String(length=24), nullable=False),
            sa.Column('severity', sa.String(length=12), nullable=False, server_default=sa.text("'warning'")),

            # Valeurs
            sa.Column('current_value', sa.Numeric(18, 6), nullable=False),
            sa.Column('threshold_pct_reached', sa.Integer(), nullable=False),
            sa.Column('message', sa.String(length=500), nullable=False),

            # Statut
            sa.Column('status', sa.String(length=16), nullable=False, server_default=sa.text("'active'")),

            # Acknowledgement
            sa.Column('acknowledged_by', sa.String(length=36), nullable=True),
            sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),

            # Timestamps
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text("timezone('utc', now())")),

            # Constraints
            sa.PrimaryKeyConstraint('id'),
            sa.ForeignKeyConstraint(['limit_id'], ['ai_usage_limits.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['acknowledged_by'], ['users.id'], ondelete='SET NULL'),
            sa.CheckConstraint("alert_type IN ('threshold_reached', 'limit_exceeded', 'anomaly_detected')", name='ck_ai_alert_type'),
            sa.CheckConstraint("severity IN ('info', 'warning', 'critical')", name='ck_ai_alert_severity'),
            sa.CheckConstraint("status IN ('active', 'acknowledged', 'resolved')", name='ck_ai_alert_status'),
        )

        # Index
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_limit_id'):
            op.create_index('ix_ai_usage_alerts_limit_id', 'ai_usage_alerts', ['limit_id'])
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_tenant_id'):
            op.create_index('ix_ai_usage_alerts_tenant_id', 'ai_usage_alerts', ['tenant_id'])
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_user_id'):
            op.create_index('ix_ai_usage_alerts_user_id', 'ai_usage_alerts', ['user_id'])
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_feature_key'):
            op.create_index('ix_ai_usage_alerts_feature_key', 'ai_usage_alerts', ['feature_key'])
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_alert_type'):
            op.create_index('ix_ai_usage_alerts_alert_type', 'ai_usage_alerts', ['alert_type'])
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_severity'):
            op.create_index('ix_ai_usage_alerts_severity', 'ai_usage_alerts', ['severity'])
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_status'):
            op.create_index('ix_ai_usage_alerts_status', 'ai_usage_alerts', ['status'])
        if not index_exists('ai_usage_alerts', 'ix_ai_usage_alerts_created_at'):
            op.create_index('ix_ai_usage_alerts_created_at', 'ai_usage_alerts', ['created_at'])

        # Index composite
        if not index_exists('ai_usage_alerts', 'ix_ai_alert_status_created'):
            op.create_index('ix_ai_alert_status_created', 'ai_usage_alerts', ['status', 'created_at'])


def downgrade() -> None:
    """
    Supprime le système de tracking d'utilisation IA.
    """

    # 1. Supprimer ai_usage_alerts
    if table_exists('ai_usage_alerts'):
        # Index
        for idx in [
            'ix_ai_alert_status_created',
            'ix_ai_usage_alerts_created_at',
            'ix_ai_usage_alerts_status',
            'ix_ai_usage_alerts_severity',
            'ix_ai_usage_alerts_alert_type',
            'ix_ai_usage_alerts_feature_key',
            'ix_ai_usage_alerts_user_id',
            'ix_ai_usage_alerts_tenant_id',
            'ix_ai_usage_alerts_limit_id',
        ]:
            if index_exists('ai_usage_alerts', idx):
                op.drop_index(idx, table_name='ai_usage_alerts')
        op.drop_table('ai_usage_alerts')

    # 2. Supprimer ai_usage_limits
    if table_exists('ai_usage_limits'):
        # Index
        for idx in [
            'ix_ai_limit_feature_active',
            'ix_ai_limit_user_active',
            'ix_ai_limit_scope_active',
            'ix_ai_usage_limits_is_active',
            'ix_ai_usage_limits_limit_type',
            'ix_ai_usage_limits_feature_key',
            'ix_ai_usage_limits_user_id',
            'ix_ai_usage_limits_tenant_id',
            'ix_ai_usage_limits_scope',
        ]:
            if index_exists('ai_usage_limits', idx):
                op.drop_index(idx, table_name='ai_usage_limits')
        op.drop_table('ai_usage_limits')

    # 3. Supprimer ai_usage_logs
    if table_exists('ai_usage_logs'):
        # Index
        for idx in [
            'ix_ai_usage_tenant_feature_created',
            'ix_ai_usage_provider_model',
            'ix_ai_usage_feature_created',
            'ix_ai_usage_user_created',
            'ix_ai_usage_logs_created_at',
            'ix_ai_usage_logs_status',
            'ix_ai_usage_logs_model',
            'ix_ai_usage_logs_provider',
            'ix_ai_usage_logs_feature_key',
            'ix_ai_usage_logs_run_id',
            'ix_ai_usage_logs_function_id',
            'ix_ai_usage_logs_user_id',
            'ix_ai_usage_logs_tenant_id',
        ]:
            if index_exists('ai_usage_logs', idx):
                op.drop_index(idx, table_name='ai_usage_logs')
        op.drop_table('ai_usage_logs')
