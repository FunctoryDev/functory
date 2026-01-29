# alembic/versions/0771cc8694f3_changement_de_la_table_de_monetization.py
from alembic import op
import sqlalchemy as sa

revision = "0771cc8694f3"
down_revision = "dd3b03973178"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    def has_column(table_name: str, column_name: str) -> bool:
        insp = sa.inspect(bind)
        cols = [c["name"] for c in insp.get_columns(table_name)]
        return column_name in cols

    def existing_check_names(table_name: str) -> set[str]:
        insp = sa.inspect(bind)
        try:
            cks = insp.get_check_constraints(table_name)
            return {c.get("name") for c in cks if c.get("name")}
        except Exception:
            return set()

    # --- PostgreSQL : opérations directes, plus simples
    if dialect == "postgresql":
        if not has_column("function_monetization", "price_fixed_tokens"):
            op.add_column(
                "function_monetization",
                sa.Column("price_fixed_tokens", sa.Numeric(18, 6), nullable=False, server_default="0"),
            )

        if not has_column("function_monetization", "platform_share_pct"):
            op.add_column(
                "function_monetization",
                sa.Column("platform_share_pct", sa.Integer(), nullable=False, server_default="30"),
            )

        # price_per_second_tokens : Integer -> Numeric(18,6) avec USING
        op.alter_column(
            "function_monetization",
            "price_per_second_tokens",
            type_=sa.Numeric(18, 6),
            existing_type=sa.Integer(),
            postgresql_using="price_per_second_tokens::numeric",
        )

        # Normalisation de creator_share_pct (au cas où)
        op.alter_column(
            "function_monetization",
            "creator_share_pct",
            existing_type=sa.Integer(),
            nullable=False,
            server_default="70",
        )

        # Check constraints : ne les crée que si absentes
        ex_ck = existing_check_names("function_monetization")
        if "ck_fnm_creator_share" not in ex_ck:
            op.create_check_constraint(
                "ck_fnm_creator_share",
                "function_monetization",
                "creator_share_pct >= 0 AND creator_share_pct <= 100",
            )
        if "ck_fnm_platform_share" not in ex_ck:
            op.create_check_constraint(
                "ck_fnm_platform_share",
                "function_monetization",
                "platform_share_pct >= 0 AND platform_share_pct <= 100",
            )
        if "ck_fnm_split_100" not in ex_ck:
            op.create_check_constraint(
                "ck_fnm_split_100",
                "function_monetization",
                "(creator_share_pct + platform_share_pct) = 100",
            )

        # Sécurise les NULL résiduels (selon backend)
        op.execute("UPDATE function_monetization SET price_fixed_tokens = 0 WHERE price_fixed_tokens IS NULL;")
        op.execute("UPDATE function_monetization SET platform_share_pct = 30 WHERE platform_share_pct IS NULL;")
        op.execute("UPDATE function_monetization SET creator_share_pct = 70 WHERE creator_share_pct IS NULL;")

    # --- SQLite (ou autres) : batch_alter_table obligatoire
    else:
        with op.batch_alter_table("function_monetization") as batch:
            if not has_column("function_monetization", "price_fixed_tokens"):
                batch.add_column(
                    sa.Column("price_fixed_tokens", sa.Numeric(18, 6), nullable=False, server_default="0")
                )
            if not has_column("function_monetization", "platform_share_pct"):
                batch.add_column(
                    sa.Column("platform_share_pct", sa.Integer(), nullable=False, server_default="30")
                )

            batch.alter_column(
                "price_per_second_tokens",
                type_=sa.Numeric(18, 6),
                existing_type=sa.Integer(),
                existing_nullable=True,
            )
            batch.alter_column(
                "creator_share_pct",
                existing_type=sa.Integer(),
                nullable=False,
                server_default="70",
            )

            # On ne DROP rien ; on (re)crée les contraintes avec des noms stables
            # (sur SQLite, la table est reconstruite, donc pas de duplication)
            batch.create_check_constraint(
                "ck_fnm_creator_share",
                "creator_share_pct >= 0 AND creator_share_pct <= 100",
            )
            batch.create_check_constraint(
                "ck_fnm_platform_share",
                "platform_share_pct >= 0 AND platform_share_pct <= 100",
            )
            batch.create_check_constraint(
                "ck_fnm_split_100",
                "(creator_share_pct + platform_share_pct) = 100",
            )

        op.execute("UPDATE function_monetization SET price_fixed_tokens = 0 WHERE price_fixed_tokens IS NULL;")
        op.execute("UPDATE function_monetization SET platform_share_pct = 30 WHERE platform_share_pct IS NULL;")
        op.execute("UPDATE function_monetization SET creator_share_pct = 70 WHERE creator_share_pct IS NULL;")


def downgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    # Downgrade minimal : on supprime les nouvelles colonnes et on repasse le variable en Integer
    if dialect == "postgresql":
        # Supprime les checks si présents (safe IF EXISTS en SQL natif)
        op.execute("ALTER TABLE function_monetization DROP CONSTRAINT IF EXISTS ck_fnm_split_100;")
        op.execute("ALTER TABLE function_monetization DROP CONSTRAINT IF EXISTS ck_fnm_platform_share;")
        op.execute("ALTER TABLE function_monetization DROP CONSTRAINT IF EXISTS ck_fnm_creator_share;")

        op.alter_column(
            "function_monetization",
            "price_per_second_tokens",
            type_=sa.Integer(),
            existing_type=sa.Numeric(18, 6),
            postgresql_using="round(price_per_second_tokens)::integer",
        )
        # Drop colonnes ajoutées
        op.drop_column("function_monetization", "platform_share_pct")
        op.drop_column("function_monetization", "price_fixed_tokens")

    else:
        with op.batch_alter_table("function_monetization") as batch:
            # Pas d’IF EXISTS en batch → best effort
            try:
                batch.drop_constraint("ck_fnm_split_100", type_="check")
            except Exception:
                pass
            try:
                batch.drop_constraint("ck_fnm_platform_share", type_="check")
            except Exception:
                pass
            try:
                batch.drop_constraint("ck_fnm_creator_share", type_="check")
            except Exception:
                pass

            batch.alter_column(
                "price_per_second_tokens",
                type_=sa.Integer(),
                existing_type=sa.Numeric(18, 6),
                existing_nullable=True,
            )
            if _col_exists_sqlite("function_monetization", "platform_share_pct"):
                batch.drop_column("platform_share_pct")
            if _col_exists_sqlite("function_monetization", "price_fixed_tokens"):
                batch.drop_column("price_fixed_tokens")


# Helpers SQLite-only (appelés dans downgrade batch)
def _col_exists_sqlite(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = [c["name"] for c in insp.get_columns(table)]
    return column in cols
