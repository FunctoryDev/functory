# core/models/base.py
"""
Base SQLAlchemy et utilitaires partagés pour tous les modèles.
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import DeclarativeBase

from core.config import utcnow, UTC  # noqa: F401 - re-export

__all__ = ["Base", "utcnow", "UTC", "new_uuid"]


class Base(DeclarativeBase):
    """Classe de base pour tous les modèles SQLAlchemy."""

    pass


def new_uuid() -> str:
    """Génère un nouvel UUID v4 sous forme de string."""
    return str(uuid.uuid4())
