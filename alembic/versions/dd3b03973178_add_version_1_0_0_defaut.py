# migrations/versions/a1b2c3d4e5f6_functionversion_version_nullable_default.py
from alembic import op
import sqlalchemy as sa

# Remplace ces IDs selon ton historique
revision = "dd3b03973178"
down_revision = "60bcb4334111"
branch_labels = None
depends_on = None


def upgrade():
    # Rendre nullable + ajouter default '1.0.0'
    with op.batch_alter_table("function_versions", schema=None) as batch_op:
        batch_op.alter_column(
            "version",
            existing_type=sa.String(length=20),
            nullable=True,
            server_default=sa.text("'1.0.0'"),
            existing_server_default=None,
        )


def downgrade():
    # Sécurité: si des NULL existent, on les remplace pour pouvoir remettre NOT NULL
    conn = op.get_bind()
    conn.execute(sa.text(
        "UPDATE function_versions SET version = '1.0.0' WHERE version IS NULL"
    ))

    with op.batch_alter_table("function_versions", schema=None) as batch_op:
        batch_op.alter_column(
            "version",
            existing_type=sa.String(length=20),
            nullable=False,
            server_default=None,
            existing_server_default=sa.text("'1.0.0'"),
        )
