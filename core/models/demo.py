# core/models/demo.py
"""
Modèles liés aux tokens démo (utilisateurs anonymes).
- AnonIpAllowance, DemoToken
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = ["AnonIpAllowance", "DemoToken"]


class AnonIpAllowance(Base):
    """Quota de tokens gratuits par IP."""

    __tablename__ = "anon_ip_allowances"

    ip_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    granted_tokens_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    claims_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_claim_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_claim_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), index=True
    )
    notes: Mapped[Optional[str]] = mapped_column(String(200))


class DemoToken(Base):
    """Token de démonstration pour utilisateur anonyme."""

    __tablename__ = "demo_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    ip_hash: Mapped[str] = mapped_column(String(64), index=True)
    ua_hash: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    tokens_left: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_granted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    last_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), index=True
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), index=True
    )
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (Index("ix_demo_tokens_ip_recent", "ip_hash", "created_at"),)
