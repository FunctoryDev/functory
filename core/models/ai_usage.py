# core/models/ai_usage.py
"""
Modèles liés au tracking d'utilisation IA.
- AIUsageLog, AIUsageLimit, AIUsageAlert
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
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

__all__ = ["AIUsageLog", "AIUsageLimit", "AIUsageAlert"]


class AIUsageLog(Base):
    """Log d'appel à un service IA externe."""

    __tablename__ = "ai_usage_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    # Contexte
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    function_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("runs.id", ondelete="SET NULL"), index=True, nullable=True
    )

    # Feature
    feature_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    # Provider/Model
    provider: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    model: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    # Métriques
    tokens_input: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_output: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 8), nullable=False, default=Decimal("0"), server_default=text("0")
    )
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Statut
    status: Mapped[str] = mapped_column(
        String(16), default="success", server_default=text("'success'"), nullable=False, index=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Metadata
    metadata_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        Index("ix_ai_usage_user_created", "user_id", "created_at"),
        Index("ix_ai_usage_feature_created", "feature_key", "created_at"),
        Index("ix_ai_usage_provider_model", "provider", "model"),
        Index("ix_ai_usage_tenant_feature_created", "tenant_id", "feature_key", "created_at"),
    )


class AIUsageLimit(Base):
    """Limites d'utilisation IA configurables."""

    __tablename__ = "ai_usage_limits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    # Scope
    scope: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    tenant_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True
    )
    feature_key: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)

    # Limite
    limit_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    period: Mapped[str] = mapped_column(String(16), nullable=False)
    limit_value: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)

    # Alertes
    alert_threshold_pct: Mapped[int] = mapped_column(
        Integer, default=80, server_default=text("80"), nullable=False
    )
    action_on_limit: Mapped[str] = mapped_column(
        String(16), default="block", server_default=text("'block'"), nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False, index=True
    )
    description: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "scope IN ('global', 'tenant', 'user', 'feature')", name="ck_ai_limit_scope"
        ),
        CheckConstraint(
            "limit_type IN ('requests', 'tokens', 'cost_usd')", name="ck_ai_limit_type"
        ),
        CheckConstraint(
            "period IN ('minute', 'hour', 'day', 'week', 'month', 'lifetime')",
            name="ck_ai_limit_period",
        ),
        CheckConstraint(
            "action_on_limit IN ('block', 'warn', 'log')", name="ck_ai_limit_action"
        ),
        CheckConstraint(
            "alert_threshold_pct >= 0 AND alert_threshold_pct <= 100",
            name="ck_ai_limit_threshold",
        ),
        CheckConstraint("limit_value >= 0", name="ck_ai_limit_value_positive"),
        Index("ix_ai_limit_scope_active", "scope", "is_active"),
        Index("ix_ai_limit_user_active", "user_id", "is_active"),
        Index("ix_ai_limit_feature_active", "feature_key", "is_active"),
    )


class AIUsageAlert(Base):
    """Alertes d'utilisation IA."""

    __tablename__ = "ai_usage_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    limit_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ai_usage_limits.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # Contexte
    tenant_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    feature_key: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)

    # Type
    alert_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(
        String(12), default="warning", server_default=text("'warning'"), nullable=False, index=True
    )

    # Valeurs
    current_value: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    threshold_pct_reached: Mapped[int] = mapped_column(Integer, nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)

    # Statut
    status: Mapped[str] = mapped_column(
        String(16), default="active", server_default=text("'active'"), nullable=False, index=True
    )
    acknowledged_by: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        CheckConstraint(
            "alert_type IN ('threshold_reached', 'limit_exceeded', 'anomaly_detected')",
            name="ck_ai_alert_type",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'critical')", name="ck_ai_alert_severity"
        ),
        CheckConstraint(
            "status IN ('active', 'acknowledged', 'resolved')", name="ck_ai_alert_status"
        ),
        Index("ix_ai_alert_status_created", "status", "created_at"),
    )
