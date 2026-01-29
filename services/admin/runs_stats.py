# services/admin/runs_stats.py
"""
Statistiques des runs et marge Functory sur 24h, 7j, 30j.
Accès réservé aux admins via le router parent.
"""
from __future__ import annotations
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, Run, TokenTransaction
from .utils import since

router = APIRouter()


@router.get("/runs-stats")
async def runs_stats(session: AsyncSession = Depends(get_session)) -> Dict[str, Any]:
    """
    Retourne le nombre de runs et la marge Functory (platform share)
    pour les périodes 24h, 7j, 30j.

    La marge Functory = revenus totaux - part créateurs
    = sum(debit_run + debit_price) - sum(credit_creator)
    """
    d1, _ = since(1)   # 24h
    d7, _ = since(7)   # 7 jours
    d30, _ = since(30) # 30 jours

    # ----- Runs counts by period -----
    runs_24h = await session.scalar(
        select(func.count(Run.id)).where(Run.submitted_at >= d1)
    )
    runs_7d = await session.scalar(
        select(func.count(Run.id)).where(Run.submitted_at >= d7)
    )
    runs_30d = await session.scalar(
        select(func.count(Run.id)).where(Run.submitted_at >= d30)
    )

    # ----- Completed runs counts (status = completed) -----
    completed_24h = await session.scalar(
        select(func.count(Run.id)).where(
            Run.submitted_at >= d1,
            Run.status == "completed"
        )
    )
    completed_7d = await session.scalar(
        select(func.count(Run.id)).where(
            Run.submitted_at >= d7,
            Run.status == "completed"
        )
    )
    completed_30d = await session.scalar(
        select(func.count(Run.id)).where(
            Run.submitted_at >= d30,
            Run.status == "completed"
        )
    )

    # ----- Marge Functory (platform margin) -----
    # Marge = Total débits (ce que les users paient) - Crédits créateurs (ce qu'on reverse)
    # debit_run et debit_price sont les montants facturés aux utilisateurs
    # credit_creator est la part reversée aux créateurs

    async def calc_margin(since_dt) -> Dict[str, int]:
        """Calcule les métriques de marge pour une période donnée."""
        result = await session.execute(
            select(
                # Total des débits (revenus bruts)
                func.coalesce(
                    func.sum(
                        func.case(
                            (TokenTransaction.kind.in_(["debit_run", "debit_price"]), TokenTransaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
                # Part créateurs
                func.coalesce(
                    func.sum(
                        func.case(
                            (TokenTransaction.kind == "credit_creator", TokenTransaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
            ).where(TokenTransaction.at >= since_dt)
        )
        row = result.first()
        total_debits = int(row[0] or 0)
        creator_credits = int(row[1] or 0)
        # Marge platform = ce qu'on garde (revenus - part créateurs)
        platform_margin = total_debits - creator_credits
        return {
            "total_revenue": total_debits,
            "creator_share": creator_credits,
            "platform_margin": platform_margin,
        }

    margin_24h = await calc_margin(d1)
    margin_7d = await calc_margin(d7)
    margin_30d = await calc_margin(d30)

    return {
        "runs": {
            "24h": {
                "total": int(runs_24h or 0),
                "completed": int(completed_24h or 0),
            },
            "7d": {
                "total": int(runs_7d or 0),
                "completed": int(completed_7d or 0),
            },
            "30d": {
                "total": int(runs_30d or 0),
                "completed": int(completed_30d or 0),
            },
        },
        "margin": {
            "24h": margin_24h,
            "7d": margin_7d,
            "30d": margin_30d,
        },
    }
