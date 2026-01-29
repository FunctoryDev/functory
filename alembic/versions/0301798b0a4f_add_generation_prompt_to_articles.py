"""add generation_prompt to articles

Revision ID: 0301798b0a4f
Revises: 6b4803e05fc2
Create Date: 2025-11-28 15:02:00.017581

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql  # noqa

# revision identifiers, used by Alembic.
revision: str = "0301798b0a4f"
down_revision: Union[str, None] = "6b4803e05fc2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Idempotent: n'ajoute la colonne que si elle n'existe pas déjà
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = 'articles'
                  AND column_name = 'generation_prompt'
            ) THEN
                ALTER TABLE articles
                ADD COLUMN generation_prompt TEXT;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    # Idempotent: ne drop la colonne que si elle existe
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = 'articles'
                  AND column_name = 'generation_prompt'
            ) THEN
                ALTER TABLE articles
                DROP COLUMN generation_prompt;
            END IF;
        END
        $$;
        """
    )
