# services/admin/utils.py
from __future__ import annotations
from datetime import timedelta
from typing import Tuple

from core import utcnow


def since(days: int) -> Tuple:
    """Retourne (start, now) pour une fenêtre glissante de `days` jours."""
    now = utcnow()
    return (now - timedelta(days=max(1, days))), now
