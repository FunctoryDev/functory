# core/models/ghost.py
"""
Modèles pour les comptes fantômes (ghost accounts) gérés par l'admin.
Permet de créer de la vie sur la plateforme avec des comptes automatisés.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import JSON as SA_JSON

from core.config import utcnow
from core.models.base import Base, new_uuid

__all__ = [
    "GhostAccountMeta",
    "GhostAutomation",
    "GhostAutomationLog",
]


class GhostAccountMeta(Base):
    """
    Métadonnées supplémentaires pour les comptes fantômes.
    Lié 1:1 à un User avec is_ghost=True.
    """

    __tablename__ = "ghost_account_meta"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )

    # Persona / personnalité du compte
    persona_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    persona_bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    persona_avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Configuration d'automatisation
    automation_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Types d'actions automatiques activées (JSON array)
    # ex: ["like_functions", "comment_articles", "follow_users", "run_functions"]
    enabled_actions: Mapped[list] = mapped_column(
        MutableList.as_mutable(SA_JSON),
        default=list,
        nullable=False,
        server_default=text("'[]'"),
    )

    # Limites d'actions par jour
    max_actions_per_day: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    actions_today: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_action_reset: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    # Statistiques
    total_actions_performed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_action_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Métadonnées supplémentaires (JSON flexible)
    extra_config: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class GhostAutomation(Base):
    """
    Définition d'une automatisation programmée pour les comptes fantômes.
    """

    __tablename__ = "ghost_automations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    # Type d'action: "like_function", "comment_article", "follow_user", "run_function", etc.
    action_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    # Nom descriptif
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Configuration spécifique à l'action (JSON)
    # ex: {"target_function_slug": "xxx", "comment_templates": ["Great!", "Useful!"]}
    config: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    # Activation
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    # Fréquence (en minutes, 0 = une seule fois)
    frequency_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)

    # Nombre de comptes fantômes à utiliser pour cette action
    ghost_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Randomisation (en minutes) pour éviter les patterns détectables
    randomize_delay_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)

    # Prochaine exécution prévue
    next_run_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    last_run_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Statistiques
    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    successful_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class GhostAutomationLog(Base):
    """
    Log des actions effectuées par les comptes fantômes.
    """

    __tablename__ = "ghost_automation_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)

    # Compte fantôme qui a effectué l'action
    ghost_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    # Automatisation source (peut être null si action manuelle admin)
    automation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("ghost_automations.id", ondelete="SET NULL"),
        nullable=True, index=True
    )

    # Type et détails de l'action
    action_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    action_details: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(SA_JSON),
        default=dict,
        nullable=False,
        server_default=text("'{}'"),
    )

    # Résultat
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )  # pending, success, failed
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
