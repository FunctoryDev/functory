# services/admin/security.py
from __future__ import annotations
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, AnonIpAllowance, DemoToken

router = APIRouter()


@router.get("/security")
async def security(session: AsyncSession = Depends(get_session)) -> Dict[str, Any]:
    heavy_ips = (
        await session.execute(
            select(
                AnonIpAllowance.ip_hash,
                AnonIpAllowance.granted_tokens_total,
                AnonIpAllowance.claims_count,
            )
            .order_by(desc(AnonIpAllowance.granted_tokens_total))
            .limit(50)
        )
    ).all()

    demo_tokens = (
        await session.execute(
            select(
                func.count(DemoToken.id),
                func.sum(
                    func.case(
                        (DemoToken.revoked == True, 1), else_=0  # noqa: E712
                    )
                ),
                func.sum(
                    func.case(
                        (DemoToken.expires_at < func.now(), 1), else_=0
                    )
                ),
            )
        )
    ).first()

    # Compter les tokens révoqués via la table matérialisée / vue selon ton dialecte.
    # On garde la version "générique" que tu avais :
    revoked_count = await session.scalar(
        select(func.count().select_from(select().select_from("revoked_tokens")))
    )

    return {
        "top_ip_allowances": [
            {
                "ip_hash": h,
                "granted_total": int(t or 0),
                "claims": int(c or 0),
            }
            for (h, t, c) in heavy_ips
        ],
        "demo_tokens_counts": {
            "total": int((demo_tokens or (0, 0, 0))[0] or 0),
            "revoked": int((demo_tokens or (0, 0, 0))[1] or 0),
            "expired": int((demo_tokens or (0, 0, 0))[2] or 0),
        },
        "revoked_tokens": int(revoked_count or 0),
    }
