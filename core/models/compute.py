# core/models/compute.py
"""
Modèles liés au compute et aux environnements d'exécution.
- ComputeTier, RuntimeEnvironment
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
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

__all__ = ["ComputeTier", "RuntimeEnvironment"]


class ComputeTier(Base):
    """Configuration de compute (CPU/RAM/GPU) avec pricing associé."""

    __tablename__ = "compute_tiers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    key: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    kind: Mapped[str] = mapped_column(
        String(16), default="cpu", server_default=text("'cpu'"), index=True
    )

    # Ressources
    cpu: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    memory_mb: Mapped[int] = mapped_column(Integer, nullable=False)
    gpu_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    gpu_memory_gb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Provider
    provider: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="modal",
        server_default=text("'modal'"),
        index=True,
    )
    provider_flavor: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, index=True
    )
    modal_app_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    modal_function_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # Pricing
    price_fixed_tokens: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0"), server_default=text("0")
    )
    price_per_second_tokens: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0"), server_default=text("0")
    )
    infra_cost_usd_per_second: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 8), nullable=True
    )
    margin_multiplier: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 4), nullable=True
    )

    # UX / Catalogue
    public_label: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    public_description: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("1"), index=True
    )
    tags_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        CheckConstraint("cpu >= 0", name="ck_compute_tiers_cpu_nonneg"),
        CheckConstraint("memory_mb > 0", name="ck_compute_tiers_mem_positive"),
        Index("ix_compute_tiers_kind_active", "kind", "is_active", "sort_order"),
    )


class RuntimeEnvironment(Base):
    """Environnement d'exécution (multi-langage)."""

    __tablename__ = "runtime_environments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    # Langage
    lang: Mapped[str] = mapped_column(String(20), index=True)
    lang_version: Mapped[str] = mapped_column(String(20), index=True)

    # Dépendances
    deps_lang: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )
    deps_cli: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )

    # Hash déterministe
    build_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    # Modal
    modal_env: Mapped[str] = mapped_column(
        String(24), default="main", server_default=text("'main'"), index=True
    )
    modal_image_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    modal_func_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # Build
    build_status: Mapped[str] = mapped_column(
        String(12), default="pending", server_default=text("'pending'"), index=True
    )
    build_logs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cached_size_mb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    last_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    __table_args__ = (
        UniqueConstraint("build_hash", name="uq_runtime_env_hash"),
        CheckConstraint(
            "build_status IN ('pending','built','failed')", name="ck_runtime_env_status"
        ),
        Index("ix_runtime_env_lang_ver_env", "lang", "lang_version", "modal_env"),
    )
