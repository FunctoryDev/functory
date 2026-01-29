from alembic import op
import sqlalchemy as sa

# --- Révisions ---
revision = "6bd5f1c63e15"
down_revision = "1daf540c8ce0"
branch_labels = None
depends_on = None

TABLE = "function_ratings"
COL = "rating"


def _pg_col_info(conn, table: str, column: str):
    """
    Retourne data_type, numeric_precision, numeric_scale pour (table, column)
    dans le schéma courant (current_schema()).
    """
    row = conn.execute(
        sa.text(
            """
            SELECT data_type, numeric_precision, numeric_scale
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = :t
              AND column_name = :c
            """
        ),
        {"t": table, "c": column},
    ).mappings().first()
    return dict(row) if row else None


def upgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    # Idempotent: si la colonne n'existe pas → no-op
    if dialect == "postgresql":
        info = _pg_col_info(bind, TABLE, COL)
        if not info:
            return  # table/col manquantes → rien à faire

        # Déjà au bon format ?
        is_numeric_2_1 = (
            info["data_type"] in ("numeric", "decimal")
            and (info["numeric_precision"] == 2)
            and (info["numeric_scale"] == 1)
        )
        if is_numeric_2_1:
            return  # déjà NUMERIC(2,1)

        # Sinon, on force NUMERIC(2,1)
        # (INTEGER -> NUMERIC est safe ; les valeurs 1..5 deviennent 1.0..5.0)
        op.execute(
            sa.text(
                f"ALTER TABLE {TABLE} "
                f"ALTER COLUMN {COL} TYPE NUMERIC(2,1) USING ({COL}::numeric)"
            )
        )
    else:
        # Fallback générique (autres SGBD) : tenter l'alter; si déjà fait, Alembic
        # ne repassera pas ici (versioning) mais on protège quand même.
        try:
            op.alter_column(TABLE, COL, type_=sa.Numeric(2, 1), existing_type=sa.Integer())
        except Exception:
            pass


def downgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        info = _pg_col_info(bind, TABLE, COL)
        if not info:
            return  # colonne absente → no-op

        # Si c'est déjà un entier, rien à faire
        if info["data_type"] == "integer":
            return

        # Repasser en INTEGER (⚠️ arrondi)
        op.execute(
            sa.text(
                f"ALTER TABLE {TABLE} "
                f"ALTER COLUMN {COL} TYPE INTEGER USING ROUND({COL})::integer"
            )
        )
    else:
        try:
            op.alter_column(TABLE, COL, type_=sa.Integer(), existing_type=sa.Numeric(2, 1))
        except Exception:
            pass