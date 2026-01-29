"""ajout de colonnes de prix de reduction de run pour les owners pour exec en public

Revision ID: cd473d164a36
Revises: 6bd5f1c63e15
Create Date: 2025-10-17 15:04:32.573870

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cd473d164a36'
down_revision: Union[str, None] = '6bd5f1c63e15'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    try:
        cols = [c["name"] for c in insp.get_columns(table_name)]
    except Exception:
        # Si la table n'existe pas encore dans cet environnement
        return False
    return column_name in cols


def upgrade() -> None:
    # Ajoute les colonnes si elles n'existent pas déjà
    with op.batch_alter_table("runs") as batch:
        if not _has_column("runs", "price_public_tokens"):
            batch.add_column(sa.Column("price_public_tokens", sa.Integer(), nullable=True))
        if not _has_column("runs", "price_public_paid_tokens"):
            batch.add_column(sa.Column("price_public_paid_tokens", sa.Integer(), nullable=True))
        if not _has_column("runs", "owner_discount_tokens"):
            batch.add_column(sa.Column("owner_discount_tokens", sa.Integer(), nullable=True))


def downgrade() -> None:
    # Supprime les colonnes si elles existent (ordre inverse par sécurité)
    with op.batch_alter_table("runs") as batch:
        if _has_column("runs", "owner_discount_tokens"):
            batch.drop_column("owner_discount_tokens")
        if _has_column("runs", "price_public_paid_tokens"):
            batch.drop_column("price_public_paid_tokens")
        if _has_column("runs", "price_public_tokens"):
            batch.drop_column("price_public_tokens")
