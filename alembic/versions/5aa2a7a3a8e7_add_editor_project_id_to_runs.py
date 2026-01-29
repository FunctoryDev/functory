# alembic revision: add editor_project_id to runs
from alembic import op
import sqlalchemy as sa

# --- Identifiants de migration ---
revision = "5aa2a7a3a8e7"
down_revision = "58b4f5a1460f"  # <-- remplace par ta révision précédente
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Ajout de la colonne + index (batch pour compat SQLite)
    with op.batch_alter_table("runs") as batch_op:
        batch_op.add_column(sa.Column("editor_project_id", sa.String(length=64), nullable=True))
        batch_op.create_index("ix_runs_editor_project_id", ["editor_project_id"], unique=False)

    # Backfill depuis le JSON parameters.editor_project_id
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        op.execute(
            """
            UPDATE runs
               SET editor_project_id = parameters->>'editor_project_id'
             WHERE editor_project_id IS NULL
               AND (parameters->>'editor_project_id') IS NOT NULL
            """
        )
    elif dialect == "sqlite":
        # nécessite l'extension JSON1 (présente dans la plupart des builds)
        op.execute(
            """
            UPDATE runs
               SET editor_project_id = json_extract(parameters, '$.editor_project_id')
             WHERE editor_project_id IS NULL
               AND json_extract(parameters, '$.editor_project_id') IS NOT NULL
            """
        )
    else:
        # Fallback générique (ex: MySQL/MariaDB)
        op.execute(
            """
            UPDATE runs
               SET editor_project_id = JSON_UNQUOTE(JSON_EXTRACT(parameters, '$.editor_project_id'))
             WHERE editor_project_id IS NULL
               AND JSON_EXTRACT(parameters, '$.editor_project_id') IS NOT NULL
            """
        )


def downgrade() -> None:
    # Supprime l’index puis la colonne
    with op.batch_alter_table("runs") as batch_op:
        batch_op.drop_index("ix_runs_editor_project_id")
        batch_op.drop_column("editor_project_id")
