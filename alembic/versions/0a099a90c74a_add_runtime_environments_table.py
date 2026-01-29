"""add runtime_environments table"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.dialects import postgresql as pg

# Révisions (laisse Alembic remplir ids automatiquement si besoin)
revision = "0a099a90c74a"
down_revision = "92dc7ec816c6"
branch_labels = None
depends_on = None


def _table_exists(conn, name: str) -> bool:
    insp = sa.inspect(conn)
    return name in insp.get_table_names()


def _index_exists(conn, table: str, index: str) -> bool:
    insp = sa.inspect(conn)
    return any(ix["name"] == index for ix in insp.get_indexes(table))


def upgrade() -> None:
    bind = op.get_bind()

    if not _table_exists(bind, "runtime_environments"):
        op.create_table(
            "runtime_environments",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),

            sa.Column("lang",        sa.String(length=20), nullable=False),
            sa.Column("lang_version",sa.String(length=20), nullable=False),

            # JSONB avec défaut []
            sa.Column(
                "deps_lang",
                pg.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=text("'[]'::jsonb"),
            ),
            sa.Column(
                "deps_cli",
                pg.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=text("'[]'::jsonb"),
            ),

            sa.Column("build_hash", sa.String(length=64), nullable=False, unique=True),

            sa.Column("modal_env",         sa.String(length=24), nullable=False, server_default=text("'main'")),
            sa.Column("modal_image_name",  sa.String(length=128), nullable=True),
            sa.Column("modal_func_name",   sa.String(length=128), nullable=True),

            sa.Column("build_status", sa.String(length=12), nullable=False, server_default=text("'pending'")),
            sa.Column("build_logs",   sa.Text(), nullable=True),
            sa.Column("cached_size_mb", sa.Integer(), nullable=True),

            sa.Column("created_at",   sa.DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP")),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),

            sa.CheckConstraint(
                "build_status IN ('pending','built','failed')",
                name="ck_runtime_env_status",
            ),
            sa.UniqueConstraint("build_hash", name="uq_runtime_env_hash"),
        )

    # Index composites et temporels. Création idempotente.
    if not _index_exists(bind, "runtime_environments", "ix_runtime_env_lang_ver_env"):
        op.create_index(
            "ix_runtime_env_lang_ver_env",
            "runtime_environments",
            ["lang", "lang_version", "modal_env"],
            unique=False,
        )
    if not _index_exists(bind, "runtime_environments", "ix_runtime_env_created_at"):
        op.create_index(
            "ix_runtime_env_created_at",
            "runtime_environments",
            ["created_at"],
            unique=False,
        )
    if not _index_exists(bind, "runtime_environments", "ix_runtime_env_last_used_at"):
        op.create_index(
            "ix_runtime_env_last_used_at",
            "runtime_environments",
            ["last_used_at"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _table_exists(bind, "runtime_environments"):
        # Supprime les index nommés si présents
        for ix in (
            "ix_runtime_env_lang_ver_env",
            "ix_runtime_env_created_at",
            "ix_runtime_env_last_used_at",
        ):
            if _index_exists(bind, "runtime_environments", ix):
                op.drop_index(ix, table_name="runtime_environments")

        # La contrainte unique et le check sont drop avec la table.
        op.drop_table("runtime_environments")