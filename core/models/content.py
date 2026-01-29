# core/models/content.py
"""
Modèles liés au contenu et articles.
- Article, ArticleComment, WaitlistEntry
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
    Integer,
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

__all__ = ["Article", "ArticleComment", "WaitlistEntry"]


class Article(Base):
    """Article de blog / contenu long-tail."""

    __tablename__ = "articles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(260), nullable=False)

    # Type
    short_type: Mapped[str] = mapped_column(
        String(8), default="i", server_default=text("'i'"), nullable=False, index=True
    )
    category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    tags: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )

    # Auteur
    author: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    author_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    origin_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # SEO
    meta_description: Mapped[Optional[str]] = mapped_column(String(350), nullable=True)

    # Contenu
    html: Mapped[str] = mapped_column(Text, nullable=False)
    generation_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_format: Mapped[str] = mapped_column(
        String(8), nullable=False, default="html", server_default=text("'html'")
    )

    # Stats
    word_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    reading_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Statut
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="published",
        server_default=text("'published'"),
        index=True,
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    # Compteurs
    views_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Extra
    extra_json: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    __table_args__ = (Index("ix_articles_status_pub", "status", "published_at"),)


class ArticleComment(Base):
    """Commentaire sur un article."""

    __tablename__ = "article_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    article_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("articles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    author_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    body: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("article_comments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(12), default="active", server_default=text("'active'"), nullable=False, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    edited_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('active','hidden','deleted')", name="ck_article_comments_status"
        ),
    )


class WaitlistEntry(Base):
    """Entrée dans la liste d'attente."""

    __tablename__ = "waitlist_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None, index=True
    )
    developer: Mapped[Optional[bool]] = mapped_column(Boolean, default=None)

    # Parrainage
    ref_code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    referred_by_code: Mapped[Optional[str]] = mapped_column(
        String(12), index=True, nullable=True
    )
    confirmed_referrals: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, index=True
    )
    activated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), default=None, index=True
    )

    # Session publique
    wl_token: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    __table_args__ = (
        UniqueConstraint("email", name="uq_waitlist_email"),
        UniqueConstraint("ref_code", name="uq_waitlist_ref_code"),
        Index("ix_waitlist_prio", "confirmed_referrals", "created_at"),
    )
