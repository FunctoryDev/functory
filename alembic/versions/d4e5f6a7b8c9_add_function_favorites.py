"""add function_favorites table (idempotent)

User favorites for published functions.
"""

from alembic import op
import sqlalchemy as sa

revision = "d4e5f6a7b8c9"
down_revision = "c3d4e5f6a7b8"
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

    # 1) Table
    if not _has_table(conn, "function_favorites"):
        op.create_table(
            "function_favorites",
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("function_id", sa.String(length=36), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("user_id", "function_id"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["function_id"], ["functions.id"], ondelete="CASCADE"),
        )

    # 2) Indexes
    if not _has_index(conn, "function_favorites", "ix_favorite_function_id"):
        op.create_index("ix_favorite_function_id", "function_favorites", ["function_id"])

    if not _has_index(conn, "function_favorites", "ix_favorite_user_created"):
        op.create_index(
            "ix_favorite_user_created",
            "function_favorites",
            ["user_id", "created_at"],
        )

    if not _has_index(conn, "function_favorites", "ix_favorite_function_created"):
        op.create_index(
            "ix_favorite_function_created",
            "function_favorites",
            ["function_id", "created_at"],
        )


def downgrade() -> None:
    conn = op.get_bind()

    if _has_index(conn, "function_favorites", "ix_favorite_function_created"):
        op.drop_index("ix_favorite_function_created", table_name="function_favorites")
    if _has_index(conn, "function_favorites", "ix_favorite_user_created"):
        op.drop_index("ix_favorite_user_created", table_name="function_favorites")
    if _has_index(conn, "function_favorites", "ix_favorite_function_id"):
        op.drop_index("ix_favorite_function_id", table_name="function_favorites")

    if _has_table(conn, "function_favorites"):
        op.drop_table("function_favorites")
