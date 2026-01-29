# core/models/social.py
"""
Modèles liés aux interactions sociales.
- UserFollow, FunctionFavorite, FunctionRating, FunctionReport, Feedback
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = [
    "UserFollow",
    "FunctionFavorite",
    "FunctionRating",
    "FunctionReport",
    "Feedback",
]


class UserFollow(Base):
    """Relation de suivi entre utilisateurs."""

    __tablename__ = "user_follows"

    follower_user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    followed_user_id: Mapped[str] = mapped_column(String(36), primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    __table_args__ = (
        CheckConstraint(
            "follower_user_id <> followed_user_id", name="ck_follow_no_self"
        ),
        Index("ix_follow_followed_created", "followed_user_id", "created_at"),
        Index("ix_follow_follower_created", "follower_user_id", "created_at"),
    )


class FunctionFavorite(Base):
    """Fonction mise en favoris par un utilisateur."""

    __tablename__ = "function_favorites"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    function_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("functions.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    __table_args__ = (
        Index("ix_favorite_user_created", "user_id", "created_at"),
        Index("ix_favorite_function_created", "function_id", "created_at"),
    )


class FunctionRating(Base):
    """Note donnée par un utilisateur à une fonction."""

    __tablename__ = "function_ratings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    function_id: Mapped[str] = mapped_column(String(36), index=True)
    function_version_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    rating: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)  # 1.0 à 5.0
    comment: Mapped[Optional[str]] = mapped_column(String(600))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "function_id",
            "function_version_id",
            name="uq_rating_one_per_user_version",
        ),
    )


class FunctionReport(Base):
    """Signalement d'une fonction."""

    __tablename__ = "function_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    reporter_user_id: Mapped[str] = mapped_column(String(36), index=True)
    function_id: Mapped[str] = mapped_column(String(36), index=True)
    function_version_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    reason: Mapped[str] = mapped_column(String(120))
    details: Mapped[Optional[str]] = mapped_column(String(800))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )


class Feedback(Base):
    """Retour utilisateur (alpha testing)."""

    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    page: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    feature: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    logs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    screenshot_base64: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    __table_args__ = (Index("ix_feedback_tenant_created", "tenant_id", "created_at"),)
