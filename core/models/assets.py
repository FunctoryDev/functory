# core/models/assets.py
"""
Modèles liés aux fichiers et uploads.
- FileAsset, UploadSession
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import JSON as SA_JSON

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = ["FileAsset", "UploadSession"]


class FileAsset(Base):
    """Fichier uploadé (images, médias, etc.)."""

    __tablename__ = "file_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    bucket: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # 'public' | 'private' | 'tmp'
    object_key: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    asset_kind: Mapped[str] = mapped_column(
        String(64), nullable=False, default="user_upload"
    )
    visibility: Mapped[str] = mapped_column(
        String(16), nullable=False, default="private"
    )  # private|tenant|public

    # Versioning / parenté
    parent_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("file_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent: Mapped["FileAsset"] = relationship(
        "FileAsset",
        remote_side=lambda: [FileAsset.id],
        lazy="selectin",
        passive_deletes=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Métadonnées fichier
    content_type: Mapped[str] = mapped_column(
        String(200), default="application/octet-stream"
    )
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    etag: Mapped[Optional[str]] = mapped_column(String(128), default=None)
    sha256: Mapped[Optional[str]] = mapped_column(String(80), default=None)

    # Statut
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="initiated"
    )  # initiated|open|completed|aborted|expired

    # JSON extensible
    metadata_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )
    tags_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None
    )
    retention_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None
    )

    __table_args__ = (
        UniqueConstraint("bucket", "object_key", name="uq_file_assets_bucket_key"),
        CheckConstraint(
            "visibility IN ('private','tenant','public')", name="ck_file_assets_visibility"
        ),
        CheckConstraint(
            "status IN ('initiated','open','completed','aborted','expired')",
            name="ck_file_assets_status",
        ),
        CheckConstraint(
            "bucket IN ('public','private','tmp')", name="ck_file_assets_bucket"
        ),
        Index("ix_file_assets_tenant_user", "tenant_id", "user_id"),
        Index("ix_file_assets_tenant_kind", "tenant_id", "asset_kind"),
        Index("ix_file_assets_tenant_visibility", "tenant_id", "visibility"),
    )


class UploadSession(Base):
    """Session d'upload en cours."""

    __tablename__ = "upload_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    file_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("file_assets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    bucket: Mapped[str] = mapped_column(String(32), nullable=False)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    upload_id: Mapped[Optional[str]] = mapped_column(String(200), default=None, index=True)
    size_hint: Mapped[Optional[int]] = mapped_column(Integer, default=None)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="open"
    )  # open|completed|aborted|expired
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('open','completed','aborted','expired')",
            name="ck_upload_sessions_status",
        ),
        CheckConstraint(
            "bucket IN ('public','private','tmp')", name="ck_upload_sessions_bucket"
        ),
        Index("ix_upload_sessions_tenant_user", "tenant_id", "user_id"),
        Index("ix_upload_sessions_bucket_key", "bucket", "object_key"),
        Index("ix_upload_sessions_status_expiry", "status", "expires_at"),
    )
