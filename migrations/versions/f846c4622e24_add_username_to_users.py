# versions/<timestamp>_add_username_to_users.py
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "f846c4622e24"
down_revision = "902742957884"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('users', sa.Column('username', sa.String(length=64), nullable=True))
    op.add_column('users', sa.Column('username_updated_at', sa.DateTime(timezone=True), nullable=True))
    # index unique pour username
    op.create_index('ix_users_username', 'users', ['username'], unique=True)

def downgrade():
    op.drop_index('ix_users_username', table_name='users')
    op.drop_column('users', 'username_updated_at')
    op.drop_column('users', 'username')
