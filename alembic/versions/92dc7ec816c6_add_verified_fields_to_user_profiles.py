"""add verified fields to user_profiles (idempotent)

Revision ID: 20251021_add_verified_user_profiles
Revises: <PUT_PREVIOUS_REVISION_ID_HERE>
Create Date: 2025-10-21
"""
from alembic import op
import sqlalchemy as sa
import contextlib

# --- Identifiants de révision ---
revision = "92dc7ec816c6"
down_revision = "cd473d164a36"
branch_labels = None
depends_on = None


def _has_column(inspector, table: str, column: str) -> bool:
    return column in {c["name"] for c in inspector.get_columns(table)}


def _has_index(inspector, table: str, index: str) -> bool:
    return index in {i["name"] for i in inspector.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # --- verified (bool NOT NULL, default False au moment de l'ajout) ---
    if not _has_column(insp, "user_profiles", "verified"):
        op.add_column(
            "user_profiles",
            sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        )
        # Retire la default DB (on garde le default côté ORM uniquement)
        with contextlib.suppress(Exception):
            op.alter_column(
                "user_profiles",
                "verified",
                server_default=None,
                existing_type=sa.Boolean(),
                existing_nullable=False,
            )

    # --- verified_at (timestamp tz null) ---
    if not _has_column(insp, "user_profiles", "verified_at"):
        op.add_column(
            "user_profiles",
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        )

    # --- verified_reason (varchar(200) null) ---
    if not _has_column(insp, "user_profiles", "verified_reason"):
        op.add_column(
            "user_profiles",
            sa.Column("verified_reason", sa.String(length=200), nullable=True),
        )

    # --- index sur verified ---
    if not _has_index(insp, "user_profiles", "ix_user_profiles_verified"):
        op.create_index(
            "ix_user_profiles_verified",
            "user_profiles",
            ["verified"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # Drop index si présent
    if _has_index(insp, "user_profiles", "ix_user_profiles_verified"):
        op.drop_index("ix_user_profiles_verified", table_name="user_profiles")

    # Drop colonnes si présentes (dans l'ordre inverse)
    if _has_column(insp, "user_profiles", "verified_reason"):
        op.drop_column("user_profiles", "verified_reason")
    if _has_column(insp, "user_profiles", "verified_at"):
        op.drop_column("user_profiles", "verified_at")
    if _has_column(insp, "user_profiles", "verified"):
        op.drop_column("user_profiles", "verified")
