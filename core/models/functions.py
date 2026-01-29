# core/models/functions.py
"""
Modèles liés aux fonctions.
- Function, FunctionVersion, FunctionExample
"""
from __future__ import annotations

from datetime import datetime
from functools import cached_property
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import JSON as SA_JSON

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = ["Function", "FunctionVersion", "FunctionExample"]


class Function(Base):
    """Une fonction publiée sur la plateforme."""

    __tablename__ = "functions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    namespace: Mapped[str] = mapped_column(String(60), index=True)
    name: Mapped[str] = mapped_column(String(80), index=True)
    visibility: Mapped[str] = mapped_column(
        String(20), default="private"
    )  # "private" | "monetized"
    description: Mapped[Optional[str]] = mapped_column(Text, default=None)
    keywords: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )
    created_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        UniqueConstraint("tenant_id", "namespace", "name", name="uq_fn_per_tenant"),
    )


class FunctionVersion(Base):
    """Une version spécifique d'une fonction."""

    __tablename__ = "function_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    function_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True, default="1.0.0", server_default=text("'1.0.0'")
    )
    manifest: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )
    entrypoint: Mapped[str] = mapped_column(String(120))
    code_inline: Mapped[Optional[str]] = mapped_column(String)
    wm_path: Mapped[Optional[str]] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (UniqueConstraint("function_id", "version", name="uq_fn_version"),)


class FunctionExample(Base):
    """Exemple d'entrées/sorties pour une version de fonction."""

    __tablename__ = "function_examples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    function_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("function_versions.id", ondelete="CASCADE"), index=True
    )
    inputs: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )
    outputs: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    @cached_property
    def summary(self) -> dict:
        return {"id": self.id, "ok": self.ok, "created_at": self.created_at.isoformat()}
