"""add compute_tier_id to runs

Revision ID: 9485d2513ebb
Revises: 01d2de1069a3
Create Date: 2025-11-24 12:01:43.784465

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9485d2513ebb"
down_revision: Union[str, None] = "01d2de1069a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


FK_NAME = "fk_runs_compute_tier_id_compute_tiers"
IDX_NAME = "ix_runs_compute_tier_id"
COL_NAME = "compute_tier_id"
TABLE_RUNS = "runs"
TABLE_COMPUTE_TIERS = "compute_tiers"


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # --- 1) Colonne compute_tier_id (si absente) -----------------------------
    cols = [c["name"] for c in insp.get_columns(TABLE_RUNS)]
    if COL_NAME not in cols:
        op.add_column(
            TABLE_RUNS,
            sa.Column(COL_NAME, sa.String(length=36), nullable=True),
        )

    # Rafraîchir la description des colonnes si besoin
    cols = [c["name"] for c in insp.get_columns(TABLE_RUNS)]

    # --- 2) Index sur compute_tier_id (si absent) ----------------------------
    idx_names = [ix["name"] for ix in insp.get_indexes(TABLE_RUNS)]
    if IDX_NAME not in idx_names and COL_NAME in cols:
        op.create_index(
            IDX_NAME,
            TABLE_RUNS,
            [COL_NAME],
        )

    # --- 3) FK vers compute_tiers.id (si absente) ----------------------------
    fk_names = [fk["name"] for fk in insp.get_foreign_keys(TABLE_RUNS) if fk.get("name")]
    if FK_NAME not in fk_names and COL_NAME in cols:
        op.create_foreign_key(
            FK_NAME,
            source_table=TABLE_RUNS,
            referent_table=TABLE_COMPUTE_TIERS,
            local_cols=[COL_NAME],
            remote_cols=["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # --- 1) Supprimer la FK si présente -------------------------------------
    fk_names = [fk["name"] for fk in insp.get_foreign_keys(TABLE_RUNS) if fk.get("name")]
    if FK_NAME in fk_names:
        op.drop_constraint(FK_NAME, TABLE_RUNS, type_="foreignkey")

    # --- 2) Supprimer l'index si présent ------------------------------------
    idx_names = [ix["name"] for ix in insp.get_indexes(TABLE_RUNS)]
    if IDX_NAME in idx_names:
        op.drop_index(IDX_NAME, table_name=TABLE_RUNS)

    # --- 3) Supprimer la colonne si présente --------------------------------
    cols = [c["name"] for c in insp.get_columns(TABLE_RUNS)]
    if COL_NAME in cols:
        op.drop_column(TABLE_RUNS, COL_NAME)
