# services/admin/leaderboards.py
from __future__ import annotations
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    get_session,
    TokenTransaction,
    DailyFunctionStats,
)
from .utils import since

router = APIRouter()


@router.get("/leaderboards")
async def leaderboards(
    window_days: int = Query(30, ge=1, le=180),
    limit: int = Query(10, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    start, _ = since(window_days)

    # Spenders (débits)
    spenders = (
        await session.execute(
            select(
                TokenTransaction.user_id,
                func.sum(-TokenTransaction.amount).label("spent"),
            )
            .where(
                TokenTransaction.at >= start,
                TokenTransaction.kind.in_(["debit_run", "debit_price"]),
            )
            .group_by(TokenTransaction.user_id)
            .order_by(desc("spent"))
            .limit(limit)
        )
    ).all()

    # Earners (créateurs)
    earners = (
        await session.execute(
            select(
                TokenTransaction.user_id,
                func.sum(TokenTransaction.amount).label("earned"),
            )
            .where(
                TokenTransaction.at >= start,
                TokenTransaction.kind == "credit_creator",
            )
            .group_by(TokenTransaction.user_id)
            .order_by(desc("earned"))
            .limit(limit)
        )
    ).all()

    # Fonctions par revenus & usage (DailyFunctionStats)
    top_fn_rev = (
        await session.execute(
            select(
                DailyFunctionStats.function_id,
                func.sum(DailyFunctionStats.tokens_billed).label("tb"),
            )
            .where(DailyFunctionStats.day >= start)
            .group_by(DailyFunctionStats.function_id)
            .order_by(desc("tb"))
            .limit(limit)
        )
    ).all()

    top_fn_runs = (
        await session.execute(
            select(
                DailyFunctionStats.function_id,
                func.sum(DailyFunctionStats.runs_succeeded).label("rs"),
            )
            .where(DailyFunctionStats.day >= start)
            .group_by(DailyFunctionStats.function_id)
            .order_by(desc("rs"))
            .limit(limit)
        )
    ).all()

    return {
        "top_spenders": [
            {"user_id": u, "tokens_spent": int(s or 0)} for (u, s) in spenders
        ],
        "top_earners": [
            {"user_id": u, "tokens_earned": int(e or 0)} for (u, e) in earners
        ],
        "top_functions_by_revenue": [
            {"function_id": f, "tokens_billed": int(tb or 0)}
            for (f, tb) in top_fn_rev
        ],
        "top_functions_by_usage": [
            {"function_id": f, "runs_succeeded": int(rs or 0)}
            for (f, rs) in top_fn_runs
        ],
    }
