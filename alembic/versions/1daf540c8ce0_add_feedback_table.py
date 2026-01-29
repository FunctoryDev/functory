"""add feedback table (idempotent)"""

from alembic import op
import sqlalchemy as sa

# IDs auto
revision = "1daf540c8ce0"
down_revision = "5aa2a7a3a8e7"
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
    if not _has_table(conn, "feedback"):
        op.create_table(
            "feedback",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("tenant_id", sa.String(length=36), nullable=False),
            sa.Column(
                "user_id",
                sa.String(length=36),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("page", sa.String(length=200), nullable=True),
            sa.Column("feature", sa.String(length=120), nullable=True),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("logs", sa.Text(), nullable=True),
            sa.Column("screenshot_base64", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
        )

    # 2) Indexes (créés seulement s’ils n’existent pas)
    if not _has_index(conn, "feedback", "ix_feedback_tenant_id"):
        op.create_index("ix_feedback_tenant_id", "feedback", ["tenant_id"])

    if not _has_index(conn, "feedback", "ix_feedback_user_id"):
        op.create_index("ix_feedback_user_id", "feedback", ["user_id"])

    if not _has_index(conn, "feedback", "ix_feedback_created_at"):
        op.create_index("ix_feedback_created_at", "feedback", ["created_at"])

    if not _has_index(conn, "feedback", "ix_feedback_tenant_created"):
        op.create_index(
            "ix_feedback_tenant_created",
            "feedback",
            ["tenant_id", "created_at"],
        )


def downgrade() -> None:
    # On droppe prudemment : indexes puis table (si présente)
    conn = op.get_bind()

    if _has_index(conn, "feedback", "ix_feedback_tenant_created"):
        op.drop_index("ix_feedback_tenant_created", table_name="feedback")
    if _has_index(conn, "feedback", "ix_feedback_created_at"):
        op.drop_index("ix_feedback_created_at", table_name="feedback")
    if _has_index(conn, "feedback", "ix_feedback_user_id"):
        op.drop_index("ix_feedback_user_id", table_name="feedback")
    if _has_index(conn, "feedback", "ix_feedback_tenant_id"):
        op.drop_index("ix_feedback_tenant_id", table_name="feedback")

    if _has_table(conn, "feedback"):
        op.drop_table("feedback")
