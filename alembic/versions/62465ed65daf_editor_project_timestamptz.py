


from alembic import op
import sqlalchemy as sa

# Révisions
revision = "62465ed65daf"
down_revision = "a8a6795a0df0"  # remplace par la vraie
branch_labels = None
depends_on = None

def upgrade():
    op.alter_column(
        "editor_project", "created_at",
        type_=sa.TIMESTAMP(timezone=True),
        existing_type=sa.TIMESTAMP(timezone=False),
        postgresql_using="created_at AT TIME ZONE 'UTC'"
    )
    op.alter_column(
        "editor_project", "updated_at",
        type_=sa.TIMESTAMP(timezone=True),
        existing_type=sa.TIMESTAMP(timezone=False),
        postgresql_using="updated_at AT TIME ZONE 'UTC'"
    )

def downgrade():
    op.alter_column(
        "editor_project", "created_at",
        type_=sa.TIMESTAMP(timezone=False),
        existing_type=sa.TIMESTAMP(timezone=True),
        postgresql_using="created_at"
    )
    op.alter_column(
        "editor_project", "updated_at",
        type_=sa.TIMESTAMP(timezone=False),
        existing_type=sa.TIMESTAMP(timezone=True),
        postgresql_using="updated_at"
    )
