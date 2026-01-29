"""add dynamic pricing fields to function_monetization

Revision ID: b5d8f2a31c4e
Revises: a04c6a43a57a
Create Date: 2025-12-05 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b5d8f2a31c4e'
down_revision: Union[str, None] = 'a04c6a43a57a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Ajouter les colonnes pour le pricing dynamique
    op.add_column(
        'function_monetization',
        sa.Column('pricing_mode', sa.String(20), nullable=False, server_default='fixed')
    )
    op.add_column(
        'function_monetization',
        sa.Column('pricing_code', sa.Text(), nullable=True)
    )
    op.add_column(
        'function_monetization',
        sa.Column('pricing_description', sa.Text(), nullable=True)
    )


def downgrade() -> None:
    # Supprimer les colonnes
    op.drop_column('function_monetization', 'pricing_description')
    op.drop_column('function_monetization', 'pricing_code')
    op.drop_column('function_monetization', 'pricing_mode')
