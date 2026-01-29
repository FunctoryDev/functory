"""add function_trending_cache table (idempotent)

Cache pré-calculé des scores de trending pour les fonctions.
Évite de recalculer à chaque requête.
"""

from alembic import op
import sqlalchemy as sa

revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def _has_table(conn, name: str) -> bool:
    insp = sa.inspect(conn)
    return insp.has_table(name)


def _has_index(conn, table: str, index_name: str) -> bool:
    insp = sa.inspect(conn)
    try:
        idx = insp.get_indexes(table)
    except Exception:
        return False
    names = {i.get("name") for i in idx if i.get("name")}
    return index_name in names


def upgrade() -> None:
    conn = op.get_bind()

    # 1) Table function_trending_cache
    if not _has_table(conn, "function_trending_cache"):
        op.create_table(
            "function_trending_cache",
            sa.Column(
                "function_id",
                sa.String(length=36),
                sa.ForeignKey("functions.id", ondelete="CASCADE"),
                primary_key=True,
                nullable=False,
            ),
            # Scores calculés
            sa.Column("score_24h", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
            sa.Column("score_7d", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
            # Rangs
            sa.Column("rank_24h", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("rank_7d", sa.Integer(), nullable=False, server_default=sa.text("0")),
            # Métriques 24h
            sa.Column("views_24h", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("runs_24h", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("rating_count_24h", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("rating_avg_24h", sa.Numeric(3, 2), nullable=True),
            # Métriques 7d
            sa.Column("views_7d", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("runs_7d", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("rating_count_7d", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("rating_avg_7d", sa.Numeric(3, 2), nullable=True),
            # Timestamps
            sa.Column(
                "computed_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("timezone('utc', now())"),
            ),
        )

    # 2) Indexes
    if not _has_index(conn, "function_trending_cache", "ix_ftc_score_24h"):
        op.create_index("ix_ftc_score_24h", "function_trending_cache", ["score_24h"])

    if not _has_index(conn, "function_trending_cache", "ix_ftc_score_7d"):
        op.create_index("ix_ftc_score_7d", "function_trending_cache", ["score_7d"])

    if not _has_index(conn, "function_trending_cache", "ix_ftc_rank_24h"):
        op.create_index("ix_ftc_rank_24h", "function_trending_cache", ["rank_24h"])

    if not _has_index(conn, "function_trending_cache", "ix_ftc_rank_7d"):
        op.create_index("ix_ftc_rank_7d", "function_trending_cache", ["rank_7d"])


def downgrade() -> None:
    conn = op.get_bind()

    # Drop indexes first
    for idx_name in ["ix_ftc_rank_7d", "ix_ftc_rank_24h", "ix_ftc_score_7d", "ix_ftc_score_24h"]:
        if _has_index(conn, "function_trending_cache", idx_name):
            op.drop_index(idx_name, table_name="function_trending_cache")

    # Drop table
    if _has_table(conn, "function_trending_cache"):
        op.drop_table("function_trending_cache")
