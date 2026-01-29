from __future__ import annotations

from typing import Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# ============================================================================
# Alembic identifiers
# ============================================================================
revision: str = 'c12a8b8480f7'
down_revision: Union[str, None] = '0a099a90c74a'
branch_labels: Union[str, None] = None
depends_on: Union[str, None] = None

# ============================================================================
# Function Ideas Marketplace — Idempotent migration (PostgreSQL)
# Tables:
#   - function_ideas
#   - function_idea_candidates
#   - function_idea_upvotes
#   - function_idea_comments
# ============================================================================

TS_NOW = sa.text("timezone('utc', now())")


def _table_exists(bind, table_name: str) -> bool:
    insp = sa.inspect(bind)
    return table_name in insp.get_table_names()


def _index_exists(bind, table_name: str, index_name: str) -> bool:
    insp = sa.inspect(bind)
    try:
        return any(ix.get("name") == index_name for ix in insp.get_indexes(table_name))
    except Exception:
        return False


def _fk_exists(bind, table_name: str, fk_name: str) -> bool:
    insp = sa.inspect(bind)
    try:
        return any(fk.get("name") == fk_name for fk in insp.get_foreign_keys(table_name))
    except Exception:
        return False


def upgrade():
    bind = op.get_bind()

    # ----------------------------------------------------------------------
    # 1) function_ideas
    # ----------------------------------------------------------------------
    if not _table_exists(bind, "function_ideas"):
        op.create_table(
            "function_ideas",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("tenant_id", sa.String(length=36), nullable=False),

            sa.Column("creator_user_id", sa.String(length=36),
                      sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),

            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("tags", postgresql.JSONB(none_as_null=True),
                      nullable=False, server_default=sa.text("'[]'::jsonb")),

            sa.Column("status", sa.String(length=16), nullable=False, server_default="unsolved"),
            sa.Column("accepted_candidate_id", sa.String(length=36), nullable=True),
            sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("solved_by_user_id", sa.String(length=36),
                      sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

            sa.Column("upvotes_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("comments_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("candidates_count", sa.Integer(), nullable=False, server_default=sa.text("0")),

            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=TS_NOW),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=TS_NOW),
            sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False, server_default=TS_NOW),

            sa.CheckConstraint("status IN ('unsolved','solved')", name="ck_function_ideas_status"),
            sa.CheckConstraint(
                "(status <> 'solved') OR (accepted_candidate_id IS NOT NULL)",
                name="ck_function_ideas_solved_has_candidate",
            ),
        )

    # Indexes for function_ideas
    if not _index_exists(bind, "function_ideas", "ix_ideas_feed"):
        op.create_index(
            "ix_ideas_feed", "function_ideas",
            ["tenant_id", "status", "upvotes_count", "last_activity_at"]
        )
    if not _index_exists(bind, "function_ideas", "ix_function_ideas_created_at"):
        op.create_index("ix_function_ideas_created_at", "function_ideas", ["created_at"])
    if not _index_exists(bind, "function_ideas", "ix_function_ideas_updated_at"):
        op.create_index("ix_function_ideas_updated_at", "function_ideas", ["updated_at"])
    if not _index_exists(bind, "function_ideas", "ix_function_ideas_accepted_candidate"):
        op.create_index("ix_function_ideas_accepted_candidate", "function_ideas", ["accepted_candidate_id"])
    if not _index_exists(bind, "function_ideas", "ix_function_ideas_solved_by"):
        op.create_index("ix_function_ideas_solved_by", "function_ideas", ["solved_by_user_id"])

    # ----------------------------------------------------------------------
    # 2) function_idea_candidates
    # ----------------------------------------------------------------------
    if not _table_exists(bind, "function_idea_candidates"):
        op.create_table(
            "function_idea_candidates",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("tenant_id", sa.String(length=36), nullable=False),

            sa.Column("idea_id", sa.String(length=36),
                      sa.ForeignKey("function_ideas.id", ondelete="CASCADE"), nullable=False),
            sa.Column("function_id", sa.String(length=36),
                      sa.ForeignKey("functions.id", ondelete="CASCADE"), nullable=False),

            sa.Column("proposed_by_user_id", sa.String(length=36),
                      sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=False),

            sa.Column("status", sa.String(length=16), nullable=False, server_default="suggested"),
            sa.Column("note", sa.String(length=600), nullable=True),

            sa.Column("decided_by_user_id", sa.String(length=36),
                      sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reject_reason", sa.String(length=400), nullable=True),

            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=TS_NOW),

            sa.CheckConstraint(
                "status IN ('suggested','rejected','accepted')",
                name="ck_idea_candidates_status"
            ),
            sa.UniqueConstraint("idea_id", "function_id", name="uq_idea_function_once"),
        )

    if not _index_exists(bind, "function_idea_candidates", "ix_candidates_tenant_idea_status"):
        op.create_index(
            "ix_candidates_tenant_idea_status", "function_idea_candidates",
            ["tenant_id", "idea_id", "status"]
        )

    # 2.1) Add explicit FK for accepted_candidate_id now that both tables exist
    if not _fk_exists(bind, "function_ideas", "fk_ideas_accepted_candidate"):
        op.create_foreign_key(
            "fk_ideas_accepted_candidate",
            source_table="function_ideas",
            referent_table="function_idea_candidates",
            local_cols=["accepted_candidate_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )

    # ----------------------------------------------------------------------
    # 3) function_idea_upvotes
    # ----------------------------------------------------------------------
    if not _table_exists(bind, "function_idea_upvotes"):
        op.create_table(
            "function_idea_upvotes",
            sa.Column("idea_id", sa.String(length=36),
                      sa.ForeignKey("function_ideas.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("user_id", sa.String(length=36),
                      sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("tenant_id", sa.String(length=36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=TS_NOW),
        )
    if not _index_exists(bind, "function_idea_upvotes", "ix_idea_upvotes_tenant_idea"):
        op.create_index(
            "ix_idea_upvotes_tenant_idea", "function_idea_upvotes",
            ["tenant_id", "idea_id"]
        )

    # ----------------------------------------------------------------------
    # 4) function_idea_comments
    # ----------------------------------------------------------------------
    if not _table_exists(bind, "function_idea_comments"):
        op.create_table(
            "function_idea_comments",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("tenant_id", sa.String(length=36), nullable=False),

            sa.Column("idea_id", sa.String(length=36),
                      sa.ForeignKey("function_ideas.id", ondelete="CASCADE"), nullable=False),
            sa.Column("author_user_id", sa.String(length=36),
                      sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("parent_id", sa.String(length=36),
                      sa.ForeignKey("function_idea_comments.id", ondelete="SET NULL"), nullable=True),

            sa.Column("status", sa.String(length=12), nullable=False, server_default="active"),  # active|hidden|deleted
            sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),

            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=TS_NOW),

            sa.CheckConstraint("status IN ('active','hidden','deleted')", name="ck_idea_comments_status"),
        )
    if not _index_exists(bind, "function_idea_comments", "ix_comments_feed"):
        op.create_index(
            "ix_comments_feed", "function_idea_comments",
            ["tenant_id", "idea_id", "created_at"]
        )


def downgrade():
    bind = op.get_bind()

    # Drop explicit FK if present
    if _fk_exists(bind, "function_ideas", "fk_ideas_accepted_candidate"):
        op.drop_constraint("fk_ideas_accepted_candidate", "function_ideas", type_="foreignkey")

    # Drop children → parents
    if _table_exists(bind, "function_idea_comments"):
        op.drop_table("function_idea_comments")
    if _table_exists(bind, "function_idea_upvotes"):
        op.drop_table("function_idea_upvotes")
    if _table_exists(bind, "function_idea_candidates"):
        op.drop_table("function_idea_candidates")
    if _table_exists(bind, "function_ideas"):
        op.drop_table("function_ideas")
