"""add_function_liquidity_pocket

Revision ID: a1b2c3d4e5f6
Revises: f8c2d1e3a9b5
Create Date: 2025-12-06 17:00:00.000000

Ajoute le système de "poche de liquidité" pour les fonctions:
- Nouvelle table function_liquidity pour tracker le solde par fonction
- Nouvelles colonnes sur runs pour tracker les coûts réels et deltas de liquidité
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'f8c2d1e3a9b5'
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
    Crée le système de poche de liquidité.
    """

    # ========================================================================
    # 1. Table function_liquidity - Poche de liquidité par fonction
    # ========================================================================
    if not table_exists('function_liquidity'):
        op.create_table(
            'function_liquidity',
            # Clé primaire = function_id (1:1 avec functions)
            sa.Column('function_id', sa.String(length=36), nullable=False),

            # --- Soldes de liquidité ---
            # Balance actuelle de la poche (peut être négative temporairement)
            sa.Column(
                'liquidity_balance',
                sa.Numeric(18, 6),
                nullable=False,
                server_default=sa.text("0")
            ),
            # Total cumulé des contributions (excédents prix > coût)
            sa.Column(
                'total_contributed',
                sa.Numeric(18, 6),
                nullable=False,
                server_default=sa.text("0")
            ),
            # Total cumulé des absorptions (déficits coût > prix)
            sa.Column(
                'total_absorbed',
                sa.Numeric(18, 6),
                nullable=False,
                server_default=sa.text("0")
            ),

            # --- Seuils de sécurité ---
            # Seuil minimum pour être considéré "safe" (en tokens)
            sa.Column(
                'safety_threshold',
                sa.Numeric(18, 6),
                nullable=False,
                server_default=sa.text("1000")  # Défaut: 1000 tokens
            ),
            # Est-ce que la fonction est actuellement safe pour les remboursements?
            sa.Column(
                'is_refund_safe',
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false")
            ),

            # --- Statistiques ---
            # Nombre total de runs qui ont contribué
            sa.Column(
                'runs_contributed_count',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0")
            ),
            # Nombre total de runs qui ont été absorbés
            sa.Column(
                'runs_absorbed_count',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0")
            ),
            # Nombre de runs coupés pour cause de liquidité insuffisante
            sa.Column(
                'runs_cut_count',
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0")
            ),

            # --- Métadonnées ---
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

            # Contraintes
            sa.PrimaryKeyConstraint('function_id'),
            sa.ForeignKeyConstraint(
                ['function_id'],
                ['functions.id'],
                ondelete='CASCADE'
            ),
            sa.CheckConstraint(
                'total_contributed >= 0',
                name='ck_fn_liq_contrib_nonneg'
            ),
            sa.CheckConstraint(
                'total_absorbed >= 0',
                name='ck_fn_liq_absorbed_nonneg'
            ),
            sa.CheckConstraint(
                'safety_threshold >= 0',
                name='ck_fn_liq_threshold_nonneg'
            ),
        )

        # Index pour recherches rapides
        op.create_index(
            'ix_function_liquidity_is_refund_safe',
            'function_liquidity',
            ['is_refund_safe']
        )
        op.create_index(
            'ix_function_liquidity_balance',
            'function_liquidity',
            ['liquidity_balance']
        )
        op.create_index(
            'ix_function_liquidity_updated_at',
            'function_liquidity',
            ['updated_at']
        )

    # ========================================================================
    # 2. Colonnes additionnelles sur runs - Tracking des coûts et liquidité
    # ========================================================================

    # Coût réel d'infrastructure en tokens (calculé après le run)
    if not column_exists('runs', 'infra_cost_tokens'):
        op.add_column(
            'runs',
            sa.Column(
                'infra_cost_tokens',
                sa.Numeric(18, 6),
                nullable=True
            )
        )

    # Delta de liquidité: positif = contribution, négatif = absorption
    if not column_exists('runs', 'liquidity_delta'):
        op.add_column(
            'runs',
            sa.Column(
                'liquidity_delta',
                sa.Numeric(18, 6),
                nullable=True
            )
        )

    # Le run a-t-il été coupé à cause d'une liquidité insuffisante?
    if not column_exists('runs', 'was_cut_by_liquidity'):
        op.add_column(
            'runs',
            sa.Column(
                'was_cut_by_liquidity',
                sa.Boolean(),
                nullable=True,
                server_default=sa.text("false")
            )
        )

    # Snapshot du solde de liquidité au moment du run
    if not column_exists('runs', 'liquidity_balance_snapshot'):
        op.add_column(
            'runs',
            sa.Column(
                'liquidity_balance_snapshot',
                sa.Numeric(18, 6),
                nullable=True
            )
        )

    # Index pour les runs avec delta de liquidité
    if not index_exists('runs', 'ix_runs_liquidity_delta'):
        op.create_index(
            'ix_runs_liquidity_delta',
            'runs',
            ['liquidity_delta'],
            postgresql_where=sa.text('liquidity_delta IS NOT NULL')
        )

    # Index pour les runs coupés par liquidité
    if not index_exists('runs', 'ix_runs_was_cut_by_liquidity'):
        op.create_index(
            'ix_runs_was_cut_by_liquidity',
            'runs',
            ['was_cut_by_liquidity'],
            postgresql_where=sa.text('was_cut_by_liquidity = true')
        )


def downgrade() -> None:
    """
    Supprime le système de poche de liquidité.
    """

    # 1. Supprimer les index sur runs
    if index_exists('runs', 'ix_runs_was_cut_by_liquidity'):
        op.drop_index('ix_runs_was_cut_by_liquidity', table_name='runs')

    if index_exists('runs', 'ix_runs_liquidity_delta'):
        op.drop_index('ix_runs_liquidity_delta', table_name='runs')

    # 2. Supprimer les colonnes sur runs
    if column_exists('runs', 'liquidity_balance_snapshot'):
        op.drop_column('runs', 'liquidity_balance_snapshot')

    if column_exists('runs', 'was_cut_by_liquidity'):
        op.drop_column('runs', 'was_cut_by_liquidity')

    if column_exists('runs', 'liquidity_delta'):
        op.drop_column('runs', 'liquidity_delta')

    if column_exists('runs', 'infra_cost_tokens'):
        op.drop_column('runs', 'infra_cost_tokens')

    # 3. Supprimer la table function_liquidity
    if table_exists('function_liquidity'):
        # D'abord les index
        if index_exists('function_liquidity', 'ix_function_liquidity_updated_at'):
            op.drop_index('ix_function_liquidity_updated_at', table_name='function_liquidity')
        if index_exists('function_liquidity', 'ix_function_liquidity_balance'):
            op.drop_index('ix_function_liquidity_balance', table_name='function_liquidity')
        if index_exists('function_liquidity', 'ix_function_liquidity_is_refund_safe'):
            op.drop_index('ix_function_liquidity_is_refund_safe', table_name='function_liquidity')

        # Puis la table
        op.drop_table('function_liquidity')
