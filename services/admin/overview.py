# services/admin/overview.py
from __future__ import annotations
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    get_session,
    utcnow,
    User,
    ApiKey,
    Run,
    TokenTransaction,
    Function,
)
from .utils import since

router = APIRouter()


@router.get("/overview")
async def overview(session: AsyncSession = Depends(get_session)) -> Dict[str, Any]:
    now = utcnow()
    d7, _ = since(7)
    d30, _ = since(30)

    total_users = await session.scalar(select(func.count(User.id)))
    new_users_7 = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= d7)
    )
    new_users_30 = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= d30)
    )

    active_keys = await session.scalar(
        select(func.count(ApiKey.id)).where(ApiKey.active == True)  # noqa: E712
    )
    expiring_7 = await session.scalar(
        select(func.count(ApiKey.id)).where(
            ApiKey.expires_at.is_not(None),
            ApiKey.expires_at < now + func.cast(7, func.INTEGER) * func.cast(
                86400, func.INTEGER  # compat sqlite/pg : on garde simple
            ),
        )
    )
    # La logique ci-dessus est volontairement simple; si tu es en PG pur tu peux
    # remplacer par `ApiKey.expires_at < now + timedelta(days=7)`.

    # Runs 24h & durée moyenne
    d1, _ = since(1)
    runs_24 = (
        await session.execute(
            select(Run.status, func.count(Run.id))
            .where(Run.submitted_at >= d1)
            .group_by(Run.status)
        )
    ).all()

    # sqlite-friendly; en PG tu utiliserais extract(epoch from ...)
    avg_duration_s = await session.scalar(
        select(
            func.avg(
                func.coalesce(
                    func.strftime("%s", Run.finished_at)
                    - func.strftime("%s", Run.started_at),
                    0,
                )
            )
        ).where(
            Run.started_at.is_not(None),
            Run.finished_at.is_not(None),
            Run.finished_at >= d30,
        )
    )

    # Token economy (30j)
    tx_30 = (
        await session.execute(
            select(
                func.coalesce(
                    func.sum(
                        func.case(
                            (TokenTransaction.kind.in_(["debit_run", "debit_price"]), -TokenTransaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        func.case(
                            (TokenTransaction.kind == "credit_creator", TokenTransaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        func.case(
                            (TokenTransaction.kind.in_(["credit", "adjustment"]), TokenTransaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
            ).where(TokenTransaction.at >= d30)
        )
    ).first()
    debits_30, creators_30, credits_30 = [int(x or 0) for x in (tx_30 or (0, 0, 0))]
    net_30 = credits_30 + creators_30 - debits_30

    # Fonctions
    total_fn = await session.scalar(select(func.count(Function.id)))
    monetized_fn = await session.scalar(
        select(func.count(Function.id)).where(Function.visibility == "monetized")
    )
    missing_meta = await session.scalar(
        select(func.count(Function.id)).where(
            or_(
                func.length(func.coalesce(Function.description, "")) == 0,
                func.json_array_length(Function.keywords) == 0,
            )
        )
    )

    return {
        "users": {
            "total": int(total_users or 0),
            "new_7d": int(new_users_7 or 0),
            "new_30d": int(new_users_30 or 0),
        },
        "api_keys": {
            "active": int(active_keys or 0),
            "expiring_7d": int(expiring_7 or 0),
        },
        "runs_24h_by_status": {s: c for (s, c) in runs_24},
        "avg_run_duration_sec_30d": int(avg_duration_s or 0),
        "tokens_30d": {
            "debits": debits_30,
            "creator_credits": creators_30,
            "admin_credits_adjust": credits_30,
            "net": net_30,
        },
        "functions": {
            "total": int(total_fn or 0),
            "monetized": int(monetized_fn or 0),
            "missing_metadata": int(missing_meta or 0),
        },
    }
