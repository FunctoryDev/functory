# core/models/auth.py
"""
Modèles liés à l'authentification et aux utilisateurs.
- Tenant, User, UserProfile, ApiKey, RevokedToken
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import JSON as SA_JSON

from core.config import SETTINGS, utcnow
from core.models.base import Base, new_uuid

__all__ = [
    "Tenant",
    "User",
    "UserProfile",
    "ApiKey",
    "RevokedToken",
    "MCPAuthorizationCode",
    "MCPAccessToken",
    "MCPRefreshToken",
    "MCPRegisteredClient",
]


class Tenant(Base):
    """Organisation / espace de travail isolé."""

    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    enc_value: Mapped[Optional[str]] = mapped_column(String, nullable=True)


class User(Base):
    """Utilisateur de la plateforme."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[Optional[str]] = mapped_column(
        String(64), unique=True, nullable=True, index=True
    )
    username_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_moderator: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_ghost: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    # OIDC
    oidc_provider: Mapped[Optional[str]] = mapped_column(
        String(255), index=True, default=None
    )
    oidc_sub: Mapped[Optional[str]] = mapped_column(String(255), index=True, default=None)

    # Cache du solde tokens
    balance_cached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class UserProfile(Base):
    """Profil étendu d'un utilisateur (relation 1:1)."""

    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )

    # Présentation
    display_name: Mapped[Optional[str]] = mapped_column(
        String(80), nullable=True, index=True
    )
    bio: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    website_url: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    # Médias
    avatar_file_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("file_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    banner_file_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("file_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # JSON extensible
    links_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )
    prefs_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    # Compteurs cache
    followers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    following_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    # Vérification
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_reason: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)


class ApiKey(Base):
    """Clé API pour l'authentification programmatique."""

    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), default="default")
    prefix: Mapped[str] = mapped_column(String(12), index=True)
    hash: Mapped[str] = mapped_column(String(128), index=True)
    last4: Mapped[str] = mapped_column(String(4))
    enc_value: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    monthly_seconds: Mapped[int] = mapped_column(
        Integer, default=SETTINGS.default_monthly_seconds
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (UniqueConstraint("prefix", name="uq_api_key_prefix"),)


class RevokedToken(Base):
    """Tokens JWT révoqués (blacklist)."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


# ===================== MCP OAuth Models =====================


class MCPAuthorizationCode(Base):
    """Codes d'autorisation OAuth MCP (durée de vie courte: 10 min)."""

    __tablename__ = "mcp_authorization_codes"

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    client_id: Mapped[str] = mapped_column(String(255), index=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    redirect_uri: Mapped[str] = mapped_column(String(2048))
    scope: Mapped[str] = mapped_column(String(512))
    code_challenge: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    code_challenge_method: Mapped[str] = mapped_column(String(10), default="S256")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class MCPAccessToken(Base):
    """Tokens d'accès OAuth MCP (durée: 1h)."""

    __tablename__ = "mcp_access_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA256
    token_prefix: Mapped[str] = mapped_column(String(12), index=True)
    client_id: Mapped[str] = mapped_column(String(255), index=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    scope: Mapped[str] = mapped_column(String(512))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class MCPRefreshToken(Base):
    """Refresh tokens OAuth MCP (durée: 30j)."""

    __tablename__ = "mcp_refresh_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA256
    client_id: Mapped[str] = mapped_column(String(255), index=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    scope: Mapped[str] = mapped_column(String(512))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class MCPRegisteredClient(Base):
    """Clients OAuth enregistrés dynamiquement (RFC 7591)."""

    __tablename__ = "mcp_registered_clients"

    client_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    client_secret_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    client_name: Mapped[str] = mapped_column(String(255))
    redirect_uris: Mapped[str] = mapped_column(Text)  # JSON array
    grant_types: Mapped[str] = mapped_column(String(255), default="authorization_code")
    token_endpoint_auth_method: Mapped[str] = mapped_column(String(50), default="none")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
