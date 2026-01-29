# services/admin/runs.py
from __future__ import annotations
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, Run

router = APIRouter()


@router.get("/runs/recent")
async def recent_runs(
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    rows = (
        await session.execute(
            select(
                Run.id,
                Run.status,
                Run.submitted_at,
                Run.started_at,
                Run.finished_at,
                Run.deployment_name,
                Run.user_id,
                Run.api_key_id,
                Run.billed_seconds,
                Run.billed_tokens,
                Run.function_id,
            )
            .order_by(Run.submitted_at.desc())
            .limit(limit)
        )
    ).all()

    def _sec(a, b) -> int:
        if not a or not b:
            return 0
        return max(0, int((b - a).total_seconds()))

    out: List[Dict[str, Any]] = []
    for (
        rid,
        status,
        sub,
        st,
        fin,
        dep,
        uid,
        akid,
        bs,
        bt,
        fid,
    ) in rows:
        out.append(
            {
                "run_id": rid,
                "status": status,
                "submitted_at": sub.isoformat() if sub else None,
                "duration_sec": _sec(st, fin),
                "billed_seconds": int(bs or 0),
                "billed_tokens": int(bt or 0),
                "deployment": dep,
                "user_id": uid,
                "api_key_id": akid,
                "function_id": fid,
            }
        )
    return {"items": out}
