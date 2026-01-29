# services/admin/functions_quality.py
from __future__ import annotations
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, or_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, Function, DailyFunctionStats

router = APIRouter()


@router.get("/functions/quality")
async def functions_quality(
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    missing = (
        await session.execute(
            select(
                Function.id,
                Function.namespace,
                Function.name,
                Function.visibility,
            )
            .where(
                or_(
                    func.length(func.coalesce(Function.description, "")) == 0,
                    func.json_array_length(Function.keywords) == 0,
                )
            )
            .order_by(Function.created_at.desc())
            .limit(200)
        )
    ).all()

    private_but_active = (
        await session.execute(
            select(
                DailyFunctionStats.function_id,
                func.sum(DailyFunctionStats.runs_succeeded).label("rs"),
            )
            .join(Function, DailyFunctionStats.function_id == Function.id)
            .where(Function.visibility != "monetized")
            .group_by(DailyFunctionStats.function_id)
            .having(func.sum(DailyFunctionStats.runs_succeeded) > 0)
            .order_by(desc("rs"))
            .limit(50)
        )
    ).all()

    return {
      "missing_metadata": [
          {
              "function_id": i,
              "ns": ns,
              "name": n,
              "visibility": v,
          }
          for (i, ns, n, v) in missing
      ],
      "private_with_usage": [
          {"function_id": f, "runs_succeeded": int(rs or 0)}
          for (f, rs) in private_but_active
      ],
    }
