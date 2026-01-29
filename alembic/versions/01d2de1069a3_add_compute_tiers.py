"""add compute_tiers

Revision ID: 01d2de1069a3
Revises: 2ce74ec0e08f
Create Date: 2025-11-24 11:12:28.848348

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "01d2de1069a3"
down_revision: Union[str, None] = "2ce74ec0e08f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # Idempotent: si la table existe déjà, on ne fait rien
    if "compute_tiers" in insp.get_table_names():
        return

    op.create_table(
        "compute_tiers",
        # Identifiant interne
        sa.Column("id", sa.String(length=36), primary_key=True),
        # Clé logique stable: "cpu.small", "gpu.A10", ...
        sa.Column("key", sa.String(length=80), nullable=False, unique=True),
        # "cpu" | "gpu" | "mixed"
        sa.Column(
            "kind",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'cpu'"),
        ),
        # ---------- Ressources / Hardware ----------
        sa.Column("cpu", sa.Numeric(6, 3), nullable=False),
        sa.Column("memory_mb", sa.Integer(), nullable=False),
        sa.Column("gpu_type", sa.String(length=32), nullable=True),
        sa.Column("gpu_memory_gb", sa.Integer(), nullable=True),
        # ---------- Provider / backend ----------
        sa.Column(
            "provider",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'modal'"),
        ),
        sa.Column("provider_flavor", sa.String(length=64), nullable=True),
        sa.Column("modal_app_name", sa.String(length=128), nullable=True),
        sa.Column("modal_function_name", sa.String(length=128), nullable=True),
        # ---------- Pricing (tokens) ----------
        sa.Column(
            "price_fixed_tokens",
            sa.Numeric(18, 6),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "price_per_second_tokens",
            sa.Numeric(18, 6),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "infra_cost_usd_per_second",
            sa.Numeric(18, 8),
            nullable=True,
        ),
        sa.Column(
            "margin_multiplier",
            sa.Numeric(10, 4),
            nullable=True,
        ),
        # ---------- UX / Catalogue ----------
        sa.Column("public_label", sa.String(length=200), nullable=True),
        sa.Column("public_description", sa.String(length=600), nullable=True),
        sa.Column(
            "sort_order",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "tags_json",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        # ---------- Métadonnées ----------
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("timezone('utc', now())"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("timezone('utc', now())"),
        ),
        sa.CheckConstraint("cpu >= 0", name="ck_compute_tiers_cpu_nonneg"),
        sa.CheckConstraint("memory_mb > 0", name="ck_compute_tiers_mem_positive"),
    )

    # Index utiles
    op.create_index(
        "ix_compute_tiers_key",
        "compute_tiers",
        ["key"],
        unique=True,
    )
    op.create_index(
        "ix_compute_tiers_kind_active",
        "compute_tiers",
        ["kind", "is_active", "sort_order"],
    )
    op.create_index(
        "ix_compute_tiers_gpu_type",
        "compute_tiers",
        ["gpu_type"],
    )
    op.create_index(
        "ix_compute_tiers_provider",
        "compute_tiers",
        ["provider"],
    )
    op.create_index(
        "ix_compute_tiers_provider_flavor",
        "compute_tiers",
        ["provider_flavor"],
    )
    op.create_index(
        "ix_compute_tiers_created_at",
        "compute_tiers",
        ["created_at"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # Idempotent: si la table n'existe pas, on ne fait rien
    if "compute_tiers" not in insp.get_table_names():
        return

    # On tente de drop les index explicitement (best effort)
    index_names = [
        "ix_compute_tiers_key",
        "ix_compute_tiers_kind_active",
        "ix_compute_tiers_gpu_type",
        "ix_compute_tiers_provider",
        "ix_compute_tiers_provider_flavor",
        "ix_compute_tiers_created_at",
    ]
    for idx_name in index_names:
        try:
            op.drop_index(idx_name, table_name="compute_tiers")
        except Exception:
            # Si l'index n'existe pas / déjà drop, on ignore
            pass

    op.drop_table("compute_tiers")
