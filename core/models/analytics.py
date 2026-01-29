# core/models/analytics.py
"""
Modèles liés aux analytics et statistiques.
- AnalyticEvent, DailyFunctionStats, FunctionTrendingCache
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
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

__all__ = ["AnalyticEvent", "DailyFunctionStats", "FunctionTrendingCache"]


class AnalyticEvent(Base):
    """Événement analytique (vue, run, rating, etc.)."""

    __tablename__ = "analytic_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    actor_user_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    function_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    function_version_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    run_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    kind: Mapped[str] = mapped_column(
        String(32), index=True
    )  # function_view | run_* | rate | comment_create | report | follow | unfollow
    value_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )
    ip_hash: Mapped[Optional[str]] = mapped_column(String(64))
    user_agent: Mapped[Optional[str]] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class DailyFunctionStats(Base):
    """Statistiques journalières agrégées par fonction."""

    __tablename__ = "daily_function_stats"

    day: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True
    )  # 00:00Z
    tenant_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    function_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    function_version_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)

    # Compteurs
    views: Mapped[int] = mapped_column(Integer, default=0)
    runs_submitted: Mapped[int] = mapped_column(Integer, default=0)
    runs_started: Mapped[int] = mapped_column(Integer, default=0)
    runs_succeeded: Mapped[int] = mapped_column(Integer, default=0)
    runs_failed: Mapped[int] = mapped_column(Integer, default=0)

    # Facturation
    seconds_billed: Mapped[int] = mapped_column(Integer, default=0)
    tokens_billed: Mapped[int] = mapped_column(Integer, default=0)
    tokens_creator: Mapped[int] = mapped_column(Integer, default=0)

    # Ratings
    rating_sum: Mapped[int] = mapped_column(Integer, default=0)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (Index("ix_dfs_fn_day", "function_id", "day"),)


class FunctionTrendingCache(Base):
    """Cache pré-calculé des scores de trending."""

    __tablename__ = "function_trending_cache"

    function_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("functions.id", ondelete="CASCADE"), primary_key=True
    )

    # Scores calculés
    score_24h: Mapped[float] = mapped_column(
        Numeric(12, 2), nullable=False, default=0, server_default=text("0")
    )
    score_7d: Mapped[float] = mapped_column(
        Numeric(12, 2), nullable=False, default=0, server_default=text("0")
    )

    # Rangs
    rank_24h: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    rank_7d: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )

    # Métriques détaillées 24h
    views_24h: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    runs_24h: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    rating_count_24h: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    rating_avg_24h: Mapped[Optional[float]] = mapped_column(Numeric(3, 2), nullable=True)

    # Métriques détaillées 7d
    views_7d: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    runs_7d: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    rating_count_7d: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    rating_avg_7d: Mapped[Optional[float]] = mapped_column(Numeric(3, 2), nullable=True)

    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=text("timezone('utc', now())"),
    )

    __table_args__ = (
        Index("ix_ftc_score_24h", "score_24h"),
        Index("ix_ftc_score_7d", "score_7d"),
        Index("ix_ftc_rank_24h", "rank_24h"),
        Index("ix_ftc_rank_7d", "rank_7d"),
    )
