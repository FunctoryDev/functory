# core/models/ideas.py
"""
Modèles liés au marketplace d'idées.
- FunctionIdea, FunctionIdeaUpvote, FunctionIdeaCandidate, FunctionIdeaComment
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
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
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import JSON as SA_JSON

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = [
    "FunctionIdea",
    "FunctionIdeaUpvote",
    "FunctionIdeaCandidate",
    "FunctionIdeaComment",
]


class FunctionIdea(Base):
    """Idée de fonction publiée par un utilisateur."""

    __tablename__ = "function_ideas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    creator_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # Contenu
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )

    # Statut
    status: Mapped[str] = mapped_column(String(16), default="unsolved", index=True)
    accepted_candidate_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("function_idea_candidates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    accepted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    solved_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Compteurs
    upvotes_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, index=True
    )
    comments_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    candidates_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('unsolved','solved')", name="ck_function_ideas_status"
        ),
        CheckConstraint(
            "(status <> 'solved') OR (accepted_candidate_id IS NOT NULL)",
            name="ck_function_ideas_solved_has_candidate",
        ),
        Index(
            "ix_ideas_feed", "tenant_id", "status", "upvotes_count", "last_activity_at"
        ),
    )


class FunctionIdeaUpvote(Base):
    """Upvote sur une idée."""

    __tablename__ = "function_idea_upvotes"

    idea_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("function_ideas.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (Index("ix_idea_upvotes_tenant_idea", "tenant_id", "idea_id"),)


class FunctionIdeaCandidate(Base):
    """Proposition de fonction pour une idée."""

    __tablename__ = "function_idea_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    idea_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("function_ideas.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    function_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("functions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    proposed_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=False, index=True
    )

    status: Mapped[str] = mapped_column(String(16), default="suggested", index=True)
    note: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)

    decided_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    decided_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reject_reason: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('suggested','rejected','accepted')",
            name="ck_idea_candidates_status",
        ),
        UniqueConstraint("idea_id", "function_id", name="uq_idea_function_once"),
        Index("ix_candidates_tenant_idea_status", "tenant_id", "idea_id", "status"),
    )


class FunctionIdeaComment(Base):
    """Commentaire sur une idée."""

    __tablename__ = "function_idea_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    idea_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("function_ideas.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    author_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    body: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("function_idea_comments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(String(12), default="active", index=True)
    edited_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('active','hidden','deleted')", name="ck_idea_comments_status"
        ),
        Index("ix_comments_feed", "tenant_id", "idea_id", "created_at"),
    )
