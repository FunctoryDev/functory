# apis/gateway/routes/liquidity.py
"""
Liquidity pocket routes for the gateway API.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, dep_api_key, ApiKey
from ..services.liquidity import get_liquidity_status, get_or_create_liquidity

router = APIRouter(prefix="/liquidity", tags=["liquidity"])


@router.get("/function/{function_id}")
async def get_function_liquidity(
    function_id: str,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    """
    Get the liquidity status for a function.

    Returns:
        - liquidity_balance: Current balance in the liquidity pocket
        - total_contributed: Total tokens contributed over time
        - total_absorbed: Total tokens absorbed over time
        - safety_threshold: Threshold to be considered "safe"
        - is_refund_safe: Whether the function is safe for refunds
        - runs_contributed_count: Number of runs that contributed
        - runs_absorbed_count: Number of runs that absorbed
        - runs_cut_count: Number of runs cut due to insufficient liquidity
        - health_ratio: Balance / threshold (> 1 means safe)
    """
    try:
        status = await get_liquidity_status(session, function_id)
        return status
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/function/{function_id}/initialize")
async def initialize_function_liquidity(
    function_id: str,
    safety_threshold: float = 1000.0,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    """
    Initialize or get the liquidity pocket for a function.

    Args:
        function_id: ID of the function
        safety_threshold: Custom safety threshold in tokens (default: 1000)

    Returns:
        The initialized liquidity status
    """
    from decimal import Decimal

    try:
        await get_or_create_liquidity(
            session,
            function_id,
            safety_threshold=Decimal(str(safety_threshold))
        )
        await session.commit()
        status = await get_liquidity_status(session, function_id)
        return status
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
