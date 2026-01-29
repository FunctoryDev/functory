"""add articles and article_comments tables

Revision ID: 6b4803e05fc2
Revises: 9485d2513ebb
Create Date: 2025-11-26 17:32:56.063262

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql  # noqa: F401  (utile si tu veux typer plus fort plus tard)

# revision identifiers, used by Alembic.
revision: str = "6b4803e05fc2"
down_revision: Union[str, None] = "9485d2513ebb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# -------- Helpers idempotents --------

def _has_table(table_name: str, schema: str | None = None) -> bool:
    """Retourne True si la table existe déjà."""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return insp.has_table(table_name, schema=schema)


def upgrade() -> None:
    # ---- Table articles ----
    if not _has_table("articles"):
        op.create_table(
            "articles",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("slug", sa.String(length=255), nullable=False, unique=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            # Contenu principal : HTML ou Markdown rendu
            sa.Column("html", sa.Text, nullable=False),
            # Optionnel : format de la source (md, html, etc.)
            sa.Column(
                "format",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'html'"),
            ),
            sa.Column("meta_description", sa.String(length=512), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.Column(
                "is_published",
                sa.Boolean,
                nullable=False,
                server_default=sa.text("false"),
            ),
            # Auteur optionnel (tu pourras ajouter une FK vers users si besoin)
            sa.Column("author_user_id", sa.Integer, nullable=True),
            sa.UniqueConstraint("slug", name="uq_articles_slug"),
        )

    # ---- Table article_comments ----
    if not _has_table("article_comments"):
        op.create_table(
            "article_comments",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("article_id", sa.Integer, nullable=False),
            sa.Column("author_name", sa.String(length=255), nullable=True),
            sa.Column("author_email", sa.String(length=255), nullable=True),
            sa.Column("body", sa.Text, nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.Column(
                "is_approved",
                sa.Boolean,
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.ForeignKeyConstraint(
                ["article_id"],
                ["articles.id"],
                name="fk_article_comments_article_id",
                ondelete="CASCADE",
            ),
        )

        # Index seulement si la table vient d'être créée
        op.create_index(
            "ix_article_comments_article_id",
            "article_comments",
            ["article_id"],
            unique=False,
        )


def downgrade() -> None:
    # On drop d'abord la table enfant (FK vers articles)
    if _has_table("article_comments"):
        # Drop index si elle existe (si elle n'existe pas, le DROP sera ignoré par PG si IF EXISTS)
        bind = op.get_bind()
        insp = sa.inspect(bind)
        existing_indexes = {idx["name"] for idx in insp.get_indexes("article_comments")}
        if "ix_article_comments_article_id" in existing_indexes:
            op.drop_index("ix_article_comments_article_id", table_name="article_comments")

        op.drop_table("article_comments")

    if _has_table("articles"):
        op.drop_table("articles")
