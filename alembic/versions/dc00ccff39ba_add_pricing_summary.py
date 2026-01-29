"""add pricing_summary to function_monetization

Revision ID: dc00ccff39ba
Revises: 0301798b0a4f
Create Date: 2025-12-05

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = 'dc00ccff39ba'
down_revision = '0301798b0a4f'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Migration idempotente: vérifier si la colonne existe déjà
    conn = op.get_bind()
    inspector = inspect(conn)
    columns = [col['name'] for col in inspector.get_columns('function_monetization')]

    if 'pricing_summary' not in columns:
        op.add_column(
            'function_monetization',
            sa.Column('pricing_summary', sa.String(100), nullable=True)
        )


def downgrade() -> None:
    # Migration idempotente: vérifier si la colonne existe avant de la supprimer
    conn = op.get_bind()
    inspector = inspect(conn)
    columns = [col['name'] for col in inspector.get_columns('function_monetization')]

    if 'pricing_summary' in columns:
        op.drop_column('function_monetization', 'pricing_summary')
