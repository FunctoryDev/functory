"""demo tokens: anon_ip_allowances + demo_tokens (idempotent)

Revision ID: 58b4f5a1460f
Revises: ccd67cf28965
Create Date: <auto>
"""
from alembic import op
import sqlalchemy as sa

# ⚠️ Laisse Alembic remplir ces constantes lors de la création de la révision
revision = '58b4f5a1460f'
down_revision = 'ccd67cf28965'
branch_labels = None
depends_on = None


# ---------- Helpers idempotents ----------------------------------------------
def _insp():
    bind = op.get_bind()
    return sa.inspect(bind)

def _table_exists(table_name: str, schema: str | None = None) -> bool:
    insp = _insp()
    return table_name in insp.get_table_names(schema=schema)

def _index_exists(table_name: str, index_name: str, schema: str | None = None) -> bool:
    insp = _insp()
    try:
        idxs = insp.get_indexes(table_name, schema=schema)
    except Exception:
        return False
    for ix in idxs or []:
        if ix.get("name") == index_name:
            return True
    return False


def upgrade() -> None:
    schema = None  # laisse Alembic gérer (par défaut: public)

    # --- anon_ip_allowances ---------------------------------------------------
    if not _table_exists('anon_ip_allowances', schema):
        op.create_table(
            'anon_ip_allowances',
            sa.Column('ip_hash', sa.String(length=64), primary_key=True),
            sa.Column('granted_tokens_total', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('claims_count', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('first_claim_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('last_claim_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('notes', sa.String(length=200), nullable=True),
            schema=schema,
        )

    if not _index_exists('anon_ip_allowances', 'ix_anon_ip_allowances_last_seen_at', schema):
        op.create_index(
            'ix_anon_ip_allowances_last_seen_at',
            'anon_ip_allowances',
            ['last_seen_at'],
            unique=False,
            schema=schema,
        )

    # --- demo_tokens ----------------------------------------------------------
    if not _table_exists('demo_tokens', schema):
        op.create_table(
            'demo_tokens',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('ip_hash', sa.String(length=64), nullable=False),
            sa.Column('ua_hash', sa.String(length=64), nullable=True),
            sa.Column('tokens_left', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('tokens_granted', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.text('false')),
            schema=schema,
        )

    # Index utiles (requêtes fréquentes) — créés uniquement s'ils n'existent pas
    for name, cols in [
        ('ix_demo_tokens_ip_hash', ['ip_hash']),
        ('ix_demo_tokens_ua_hash', ['ua_hash']),
        ('ix_demo_tokens_created_at', ['created_at']),
        ('ix_demo_tokens_last_used_at', ['last_used_at']),
        ('ix_demo_tokens_expires_at', ['expires_at']),
        ('ix_demo_tokens_ip_recent', ['ip_hash', 'created_at']),
    ]:
        if not _index_exists('demo_tokens', name, schema):
            op.create_index(name, 'demo_tokens', cols, unique=False, schema=schema)


def downgrade() -> None:
    schema = None  # par défaut

    # --- demo_tokens: drop indexes si la table existe -------------------------
    if _table_exists('demo_tokens', schema):
        for name in [
            'ix_demo_tokens_ip_recent',
            'ix_demo_tokens_expires_at',
            'ix_demo_tokens_last_used_at',
            'ix_demo_tokens_created_at',
            'ix_demo_tokens_ua_hash',
            'ix_demo_tokens_ip_hash',
        ]:
            if _index_exists('demo_tokens', name, schema):
                op.drop_index(name, table_name='demo_tokens', schema=schema)

        # drop table
        op.drop_table('demo_tokens', schema=schema)

    # --- anon_ip_allowances ---------------------------------------------------
    if _table_exists('anon_ip_allowances', schema):
        if _index_exists('anon_ip_allowances', 'ix_anon_ip_allowances_last_seen_at', schema):
            op.drop_index('ix_anon_ip_allowances_last_seen_at', table_name='anon_ip_allowances', schema=schema)
        op.drop_table('anon_ip_allowances', schema=schema)
