# core/models/model_caching.py
"""
Modèles pour le Model Caching - cache des modèles ML sur Modal.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional, List

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import JSON as SA_JSON

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = ["ModelCachingSettings", "ModelCachingUsage"]


class ModelCachingSettings(Base):
    """
    Configuration du caching de modèles ML pour un projet.
    Un projet = une "fonction" dans l'éditeur Functory.
    """

    __tablename__ = "model_caching_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    # Ownership - liens vers tenant et user pour isolation
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    # Identifiant du projet éditeur (celui du localStorage frontend)
    project_id: Mapped[str] = mapped_column(String(64), index=True)

    # Configuration caching
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Status: inactive | pending | active | error
    status: Mapped[str] = mapped_column(
        String(20), default="inactive", nullable=False, index=True
    )
    status_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Infos sur les modèles détectés
    detected_models: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )
    estimated_size_gb: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=0, nullable=False
    )

    # Modal volume info (une fois créé)
    modal_volume_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    modal_volume_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    enabled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    disabled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        # Un seul settings par projet/user
        Index("ix_model_caching_settings_user_project", "user_id", "project_id", unique=True),
        # Index pour retrouver par tenant
        Index("ix_model_caching_settings_tenant", "tenant_id"),
    )


class ModelCachingUsage(Base):
    """
    Suivi de l'usage mensuel du caching pour la facturation.
    Une entrée par mois par settings.
    """

    __tablename__ = "model_caching_usage"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    # Lien vers les settings
    settings_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("model_caching_settings.id", ondelete="CASCADE"),
        index=True
    )

    # Ownership pour requêtes directes
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    # Période de facturation (premier du mois)
    billing_month: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    # Usage
    total_gb_cached: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=0, nullable=False
    )
    billable_gb: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=0, nullable=False
    )

    # Coût calculé ($0.20/GB/mois au-delà du 1GB gratuit)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), default=0, nullable=False
    )

    # Flags
    is_billed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stripe_invoice_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        # Une entrée par mois par settings
        Index("ix_model_caching_usage_settings_month", "settings_id", "billing_month", unique=True),
        # Index pour facturation
        Index("ix_model_caching_usage_billing", "billing_month", "is_billed"),
    )
