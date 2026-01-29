"""add compute_tier_id to runs

Revision ID: a04c6a43a57a
Revises: f846c4622e24
Create Date: 2025-11-24 12:00:17.643697

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a04c6a43a57a'
down_revision: Union[str, None] = 'f846c4622e24'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
