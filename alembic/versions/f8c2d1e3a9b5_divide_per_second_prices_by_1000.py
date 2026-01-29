"""divide_per_second_prices_by_1000

Revision ID: f8c2d1e3a9b5
Revises: e1ba5f5d7741
Create Date: 2025-12-06 16:00:00.000000

Divise tous les tarifs à la seconde par 1000 dans les tables:
- compute_tiers (price_per_second_tokens, infra_cost_usd_per_second)
- function_monetization (price_per_second_tokens)
- runs (price_per_second_tokens_snapshot)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = 'f8c2d1e3a9b5'
down_revision: Union[str, None] = 'e1ba5f5d7741'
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


def upgrade() -> None:
    """
    Divise tous les tarifs à la seconde par 1000.
    """
    # 1. compute_tiers.price_per_second_tokens
    if table_exists('compute_tiers') and column_exists('compute_tiers', 'price_per_second_tokens'):
        op.execute("""
            UPDATE compute_tiers
            SET price_per_second_tokens = price_per_second_tokens / 1000.0
            WHERE price_per_second_tokens != 0
        """)

    # 2. compute_tiers.infra_cost_usd_per_second
    if table_exists('compute_tiers') and column_exists('compute_tiers', 'infra_cost_usd_per_second'):
        op.execute("""
            UPDATE compute_tiers
            SET infra_cost_usd_per_second = infra_cost_usd_per_second / 1000.0
            WHERE infra_cost_usd_per_second IS NOT NULL AND infra_cost_usd_per_second != 0
        """)

    # 3. function_monetization.price_per_second_tokens
    if table_exists('function_monetization') and column_exists('function_monetization', 'price_per_second_tokens'):
        op.execute("""
            UPDATE function_monetization
            SET price_per_second_tokens = price_per_second_tokens / 1000.0
            WHERE price_per_second_tokens != 0
        """)

    # 4. runs.price_per_second_tokens_snapshot
    if table_exists('runs') and column_exists('runs', 'price_per_second_tokens_snapshot'):
        op.execute("""
            UPDATE runs
            SET price_per_second_tokens_snapshot = price_per_second_tokens_snapshot / 1000
            WHERE price_per_second_tokens_snapshot IS NOT NULL AND price_per_second_tokens_snapshot != 0
        """)


def downgrade() -> None:
    """
    Multiplie tous les tarifs à la seconde par 1000 pour annuler la migration.
    """
    # 1. compute_tiers.price_per_second_tokens
    if table_exists('compute_tiers') and column_exists('compute_tiers', 'price_per_second_tokens'):
        op.execute("""
            UPDATE compute_tiers
            SET price_per_second_tokens = price_per_second_tokens * 1000.0
            WHERE price_per_second_tokens != 0
        """)

    # 2. compute_tiers.infra_cost_usd_per_second
    if table_exists('compute_tiers') and column_exists('compute_tiers', 'infra_cost_usd_per_second'):
        op.execute("""
            UPDATE compute_tiers
            SET infra_cost_usd_per_second = infra_cost_usd_per_second * 1000.0
            WHERE infra_cost_usd_per_second IS NOT NULL AND infra_cost_usd_per_second != 0
        """)

    # 3. function_monetization.price_per_second_tokens
    if table_exists('function_monetization') and column_exists('function_monetization', 'price_per_second_tokens'):
        op.execute("""
            UPDATE function_monetization
            SET price_per_second_tokens = price_per_second_tokens * 1000.0
            WHERE price_per_second_tokens != 0
        """)

    # 4. runs.price_per_second_tokens_snapshot
    if table_exists('runs') and column_exists('runs', 'price_per_second_tokens_snapshot'):
        op.execute("""
            UPDATE runs
            SET price_per_second_tokens_snapshot = price_per_second_tokens_snapshot * 1000
            WHERE price_per_second_tokens_snapshot IS NOT NULL AND price_per_second_tokens_snapshot != 0
        """)
