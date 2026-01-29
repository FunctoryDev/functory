# core/models/monetization.py
"""
Modèles liés à la monétisation.
- FunctionMonetization, FunctionLiquidity, TokenTransaction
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
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = ["FunctionMonetization", "FunctionLiquidity", "TokenTransaction"]


class FunctionMonetization(Base):
    """Configuration de monétisation d'une fonction."""

    __tablename__ = "function_monetization"

    function_id: Mapped[str] = mapped_column(String(36), primary_key=True)

    # Prix
    price_fixed_tokens: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0"), server_default=text("0")
    )
    price_per_second_tokens: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0"), server_default=text("0")
    )

    # Partage des revenus
    creator_share_pct: Mapped[int] = mapped_column(
        Integer, nullable=False, default=70, server_default=text("70")
    )
    platform_share_pct: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default=text("30")
    )

    # Pricing dynamique
    pricing_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default="fixed", server_default=text("'fixed'")
    )
    pricing_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pricing_summary: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    pricing_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "creator_share_pct >= 0 AND creator_share_pct <= 100",
            name="ck_fnm_creator_share",
        ),
        CheckConstraint(
            "platform_share_pct >= 0 AND platform_share_pct <= 100",
            name="ck_fnm_platform_share",
        ),
        CheckConstraint(
            "(creator_share_pct + platform_share_pct) = 100", name="ck_fnm_split_100"
        ),
    )


class FunctionLiquidity(Base):
    """Poche de liquidité par fonction."""

    __tablename__ = "function_liquidity"

    function_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="CASCADE"), primary_key=True
    )

    # Solde actuel
    liquidity_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0"), server_default=text("0")
    )
    total_contributed: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0"), server_default=text("0")
    )
    total_absorbed: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0"), server_default=text("0")
    )
    safety_threshold: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("1000"), server_default=text("1000")
    )
    is_refund_safe: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    # Statistiques
    runs_contributed_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    runs_absorbed_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    runs_cut_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=text("timezone('utc', now())")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=text("timezone('utc', now())")
    )

    __table_args__ = (
        CheckConstraint("total_contributed >= 0", name="ck_fn_liq_contrib_nonneg"),
        CheckConstraint("total_absorbed >= 0", name="ck_fn_liq_absorbed_nonneg"),
        CheckConstraint("safety_threshold >= 0", name="ck_fn_liq_threshold_nonneg"),
        Index("ix_function_liquidity_is_refund_safe", "is_refund_safe"),
        Index("ix_function_liquidity_balance", "liquidity_balance"),
        Index("ix_function_liquidity_updated_at", "updated_at"),
    )


class TokenTransaction(Base):
    """Transaction de tokens (crédit/débit)."""

    __tablename__ = "token_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    api_key_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("api_keys.id", ondelete="SET NULL"), index=True
    )
    run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("runs.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[str] = mapped_column(
        String(24), index=True
    )  # 'credit' | 'debit_run' | 'refund' | 'adjustment' | 'credit_creator'
    amount: Mapped[int] = mapped_column(Integer)
    note: Mapped[Optional[str]] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    __table_args__ = (UniqueConstraint("run_id", "kind", name="uq_token_txn_run_kind"),)
