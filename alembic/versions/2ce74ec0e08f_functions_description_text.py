"""Make functions.description a Text (unbounded) instead of VARCHAR(600)."""

from alembic import op
import sqlalchemy as sa

# Alembic remplit ces variables lors de la génération du fichier.
revision = "2ce74ec0e08f"
down_revision = "c12a8b8480f7"
branch_labels = None
depends_on = None


def upgrade():
    """
    Idempotent côté SGBD :
    - Postgres: ALTER TYPE vers TEXT (ré-exécutable sans effet néfaste)
    - SQLite: batch_alter_table + type_=sa.Text() (la longueur n'est pas réellement contrainte)
    """
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        # Si déjà TEXT, l'opération est un no-op (ça passe).
        op.execute("ALTER TABLE functions ALTER COLUMN description TYPE TEXT")
    else:
        # Fallback générique (SQLite, etc.)
        with op.batch_alter_table("functions") as batch_op:
            batch_op.alter_column("description", type_=sa.Text())


def downgrade():
    """
    Revenir à VARCHAR(600).
    - Postgres: on tronque proprement via USING LEFT(...) pour éviter les erreurs si >600.
    - SQLite: la longueur n'est pas appliquée strictement, mais on remet le type logique.
    """
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        op.execute(
            "ALTER TABLE functions ALTER COLUMN description "
            "TYPE VARCHAR(600) USING LEFT(description, 600)"
        )
    else:
        with op.batch_alter_table("functions") as batch_op:
            batch_op.alter_column("description", type_=sa.String(length=600))
