"""add MCP OAuth persistence tables

Revision ID: h8c9d0e1f2g3
Revises: g7b8c9d0e1f2
Create Date: 2025-12-14 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = 'h8c9d0e1f2g3'
down_revision = 'g7b8c9d0e1f2'
branch_labels = None
depends_on = None


def table_exists(table_name: str) -> bool:
    """Check if a table exists in the database."""
    bind = op.get_bind()
    inspector = inspect(bind)
    return table_name in inspector.get_table_names()


def upgrade():
    # ==================== mcp_authorization_codes ====================
    if not table_exists('mcp_authorization_codes'):
        op.create_table(
            'mcp_authorization_codes',
            sa.Column('code', sa.String(64), primary_key=True),
            sa.Column('client_id', sa.String(255), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('redirect_uri', sa.String(2048), nullable=False),
            sa.Column('scope', sa.String(512), nullable=False),
            sa.Column('code_challenge', sa.String(128), nullable=True),
            sa.Column('code_challenge_method', sa.String(10), server_default='S256'),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, index=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        print("  -> Created table 'mcp_authorization_codes'")
    else:
        print("  -> Table 'mcp_authorization_codes' already exists, skipping")

    # ==================== mcp_access_tokens ====================
    if not table_exists('mcp_access_tokens'):
        op.create_table(
            'mcp_access_tokens',
            sa.Column('token_hash', sa.String(64), primary_key=True),
            sa.Column('token_prefix', sa.String(12), nullable=False, index=True),
            sa.Column('client_id', sa.String(255), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('scope', sa.String(512), nullable=False),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, index=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        )
        print("  -> Created table 'mcp_access_tokens'")
    else:
        print("  -> Table 'mcp_access_tokens' already exists, skipping")

    # ==================== mcp_refresh_tokens ====================
    if not table_exists('mcp_refresh_tokens'):
        op.create_table(
            'mcp_refresh_tokens',
            sa.Column('token_hash', sa.String(64), primary_key=True),
            sa.Column('client_id', sa.String(255), nullable=False, index=True),
            sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('scope', sa.String(512), nullable=False),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, index=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        )
        print("  -> Created table 'mcp_refresh_tokens'")
    else:
        print("  -> Table 'mcp_refresh_tokens' already exists, skipping")

    # ==================== mcp_registered_clients ====================
    if not table_exists('mcp_registered_clients'):
        op.create_table(
            'mcp_registered_clients',
            sa.Column('client_id', sa.String(255), primary_key=True),
            sa.Column('client_secret_hash', sa.String(128), nullable=True),
            sa.Column('client_name', sa.String(255), nullable=False),
            sa.Column('redirect_uris', sa.Text, nullable=False),
            sa.Column('grant_types', sa.String(255), server_default='authorization_code'),
            sa.Column('token_endpoint_auth_method', sa.String(50), server_default='none'),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        print("  -> Created table 'mcp_registered_clients'")
    else:
        print("  -> Table 'mcp_registered_clients' already exists, skipping")


def downgrade():
    # Drop tables in reverse order
    for table_name in ['mcp_registered_clients', 'mcp_refresh_tokens', 'mcp_access_tokens', 'mcp_authorization_codes']:
        if table_exists(table_name):
            op.drop_table(table_name)
            print(f"  -> Dropped table '{table_name}'")
        else:
            print(f"  -> Table '{table_name}' does not exist, nothing to drop")
