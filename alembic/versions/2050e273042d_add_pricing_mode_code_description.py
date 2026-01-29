"""add pricing_mode, pricing_code, pricing_description to function_monetization

Revision ID: 2050e273042d
Revises: dc00ccff39ba
Create Date: 2025-12-05

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text

# revision identifiers, used by Alembic.
revision = '2050e273042d'
down_revision = 'dc00ccff39ba'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = inspect(conn)
    columns = [col['name'] for col in inspector.get_columns('function_monetization')]

    if 'pricing_mode' not in columns:
        op.add_column(
            'function_monetization',
            sa.Column('pricing_mode', sa.String(20), nullable=False, server_default=text("'fixed'"))
        )

    if 'pricing_code' not in columns:
        op.add_column(
            'function_monetization',
            sa.Column('pricing_code', sa.Text(), nullable=True)
        )

    if 'pricing_description' not in columns:
        op.add_column(
            'function_monetization',
            sa.Column('pricing_description', sa.Text(), nullable=True)
        )


def downgrade() -> None:
    conn = op.get_bind()
    inspector = inspect(conn)
    columns = [col['name'] for col in inspector.get_columns('function_monetization')]

    if 'pricing_description' in columns:
        op.drop_column('function_monetization', 'pricing_description')

    if 'pricing_code' in columns:
        op.drop_column('function_monetization', 'pricing_code')

    if 'pricing_mode' in columns:
        op.drop_column('function_monetization', 'pricing_mode')
