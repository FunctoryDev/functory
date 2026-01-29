# core/models/runs.py
"""
Modèles liés à l'exécution des fonctions.
- Run, UsageLedger
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    text,
)
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import JSON as SA_JSON

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = ["Run", "UsageLedger"]


class Run(Base):
    """Exécution d'une fonction."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE")
    )
    api_key_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("api_keys.id", ondelete="SET NULL"), index=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    deployment_name: Mapped[str] = mapped_column(String(200))

    # Paramètres
    parameters: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON), default=dict, server_default=text("'{}'")
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(60), index=True)

    # Statut
    status: Mapped[str] = mapped_column(String(24), index=True, default="submitted")
    error: Mapped[Optional[str]] = mapped_column(String(500))

    # Windmill/Prefect
    prefect_flow_run_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)

    # Timestamps
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # Facturation
    billed_seconds: Mapped[Optional[int]] = mapped_column(Integer)
    billed_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    parent_run_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)

    # Fonction liée
    function_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="SET NULL"), index=True
    )
    function_version_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("function_versions.id", ondelete="SET NULL"), index=True
    )
    editor_project_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)

    # Snapshots pricing
    price_per_second_tokens_snapshot: Mapped[Optional[int]] = mapped_column(Integer)
    creator_share_pct_snapshot: Mapped[Optional[int]] = mapped_column(Integer)
    price_public_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    price_public_paid_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    owner_discount_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Compute tier
    compute_tier_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("compute_tiers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    # Cluster job tracking
    cluster_job_id: Mapped[Optional[str]] = mapped_column(
        String(64), index=True, nullable=True
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancel_reason: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Liquidity pocket tracking
    infra_cost_tokens: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 6), nullable=True
    )
    liquidity_delta: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 6), nullable=True
    )
    was_cut_by_liquidity: Mapped[Optional[bool]] = mapped_column(
        Boolean, nullable=True, default=False, server_default=text("false")
    )
    liquidity_balance_snapshot: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 6), nullable=True
    )


class UsageLedger(Base):
    """Journal d'utilisation (secondes consommées)."""

    __tablename__ = "usage_ledger"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE")
    )
    api_key_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("api_keys.id", ondelete="SET NULL"), index=True
    )
    run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("runs.id", ondelete="SET NULL"), index=True
    )
    seconds: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(24), default="run")
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    note: Mapped[Optional[str]] = mapped_column(String(200))
