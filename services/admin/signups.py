# services/admin/signups.py
from __future__ import annotations
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, User
from .utils import since

router = APIRouter()


@router.get("/signups")
async def signups_dashboard(
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Dashboard des inscriptions utilisateurs.

    Renvoie :
      - stats.total      : nb total d'utilisateurs
      - stats.last_24h   : nb créés sur les dernières 24h
      - stats.last_7d    : nb créés sur les 7 derniers jours
      - stats.last_30d   : nb créés sur les 30 derniers jours
      - stats.last_365d  : nb créés sur les 365 derniers jours
      - latest           : 10 derniers comptes créés
    """

    d1, _ = since(1)      # ~24h glissantes
    d7, _ = since(7)
    d30, _ = since(30)
    d365, _ = since(365)

    total_users = await session.scalar(select(func.count(User.id)))
    last_24h = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= d1)
    )
    last_7d = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= d7)
    )
    last_30d = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= d30)
    )
    last_365d = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= d365)
    )

    # Derniers 10 users
    rows = (
        await session.execute(
            select(
                User.id,
                User.email,
                User.created_at,
                User.is_admin,
            )
            .order_by(User.created_at.desc())
            .limit(10)
        )
    ).all()

    latest: List[Dict[str, Any]] = []
    for uid, email, created_at, is_admin in rows:
        latest.append(
            {
                "id": uid,
                "email": email,
                "created_at": created_at.isoformat() if created_at else None,
                "is_admin": bool(is_admin),
            }
        )

    return {
        "stats": {
            "total": int(total_users or 0),
            "last_24h": int(last_24h or 0),
            "last_7d": int(last_7d or 0),
            "last_30d": int(last_30d or 0),
            "last_365d": int(last_365d or 0),
        },
        "latest": latest,
    }
