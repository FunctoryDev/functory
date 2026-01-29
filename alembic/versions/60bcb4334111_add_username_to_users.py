"""add username to users"""

from alembic import op
import sqlalchemy as sa

# Identifiants
revision = "60bcb4334111"
down_revision = "62465ed65daf"  # ex: "4b2f2e3f1a9c"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('username', sa.String(length=64), nullable=True))
    op.add_column('users', sa.Column('username_updated_at', sa.DateTime(timezone=True), nullable=True))
    op.create_index('ix_users_username', 'users', ['username'], unique=True)


def downgrade():
    op.drop_index('ix_users_username', table_name='users')
    op.drop_column('users', 'username_updated_at')
    op.drop_column('users', 'username')