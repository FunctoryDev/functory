# services/functions_api.py
from __future__ import annotations
from typing import Optional, List, Any
from datetime import datetime

from fastapi import (
    APIRouter, Depends, HTTPException, BackgroundTasks, Query, Header, Request
)
from sqlalchemy import select, func, case, Integer, Numeric
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
import math
import re

# --- Core / Models / Deps ----------------------------------------------------
from core import (
    get_session,
    dep_jwt_user, dep_optional_jwt_user, dep_api_key,
    User, ApiKey,
    Function, FunctionVersion, FunctionExample, Run,
    _normalize_visibility_db_to_api, latest_in_list, check_quota, ensure_expected_tokens,
    seconds_between, utcnow, WM_BASE, WM_WS, WM_TOK,
)

# --- Schemas -----------------------------------------------------------------
from schemas.main import (
    # CRUD / Query
    FunctionOut, FunctionQueryOut, FunctionCreateIn, Visibility,
    # Versions / Manifest
    VersionPublishIn, FunctionVersionOut, Manifest,
    # Examples
    FunctionExampleIn, FunctionExampleOut,
    # Run
    FunctionRunIn, DevWindmillResultOut,
    # Visibility update
    VisibilityUpdateIn,
)

# Windmill client helpers (laisse ces imports si tu as déjà ces utilitaires)
# Py shim (injection préambule Python)
try:
    from .py_shim import ensure_py_marker_shim  # type: ignore
except Exception:
    from py_shim import ensure_py_marker_shim  # type: ignore


router = APIRouter(prefix="/functions", tags=["functions"])

# =============================================================================
# Router séparé pour /me/functions (même pattern que /me/runs)
# =============================================================================

from pydantic import BaseModel
from typing import List
from decimal import Decimal

my_functions_router = APIRouter(prefix="/me/functions", tags=["my-functions"])

class MyFunctionStats(BaseModel):
    total_runs: int = 0
    total_succeeded: int = 0
    total_failed: int = 0
    total_seconds_billed: int = 0
    total_tokens_earned: int = 0

class MyFunctionLiquidity(BaseModel):
    balance: float = 0.0
    is_safe: bool = False
    threshold: float = 1000.0

class MyFunctionOut(BaseModel):
    id: str
    namespace: str
    name: str
    visibility: str
    description: Optional[str] = None
    keywords: List[str] = []
    created_at: Optional[str] = None
    # Version info
    latest_version: Optional[str] = None
    versions_count: int = 0
    # Monetization
    price_per_second: float = 0.0
    price_fixed: float = 0.0
    creator_share_pct: int = 70
    # Stats
    stats: MyFunctionStats = MyFunctionStats()
    # Liquidity
    liquidity: MyFunctionLiquidity = MyFunctionLiquidity()

class MyFunctionsGlobalStats(BaseModel):
    total_functions: int = 0
    published_functions: int = 0
    private_functions: int = 0
    total_runs: int = 0
    total_succeeded: int = 0
    total_failed: int = 0
    total_seconds_billed: int = 0
    total_tokens_earned: int = 0

class MyFunctionsPageOut(BaseModel):
    items: List[MyFunctionOut]
    total: int
    page: int
    limit: int
    global_stats: MyFunctionsGlobalStats = MyFunctionsGlobalStats()


@my_functions_router.get("", response_model=MyFunctionsPageOut)
async def list_my_functions(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    visibility: Optional[str] = Query(None, description="Filter by visibility"),
    search: Optional[str] = Query(None, description="Search by name or namespace"),
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Liste toutes les fonctions créées par l'utilisateur connecté.

    Cet endpoint est sécurisé et ne retourne que les fonctions
    dont l'utilisateur est le propriétaire (created_by).

    Inclut les stats, la monétisation et le statut de liquidité.
    """
    from core import FunctionMonetization, FunctionLiquidity

    print(f"[my-functions] user.id={user.id}, email={user.email}")

    # Base query - only user's functions
    base_q = select(Function).where(Function.created_by == user.id)

    # Apply filters
    if visibility:
        base_q = base_q.where(Function.visibility == visibility)

    if search:
        search_pattern = f"%{search.lower()}%"
        base_q = base_q.where(
            (func.lower(Function.name).like(search_pattern)) |
            (func.lower(Function.namespace).like(search_pattern))
        )

    # Count total
    count_q = select(func.count()).select_from(base_q.subquery())
    total = (await session.execute(count_q)).scalar() or 0

    print(f"[my-functions] total functions found: {total}")

    # Paginate
    offset = (page - 1) * limit
    functions = (await session.execute(
        base_q.order_by(Function.created_at.desc())
        .offset(offset)
        .limit(limit)
    )).scalars().all()

    print(f"[my-functions] fetched {len(functions)} functions for page {page}")

    # Build response with enriched data
    items = []
    for fn in functions:
        # Get versions count and latest version
        versions_q = select(FunctionVersion).where(
            FunctionVersion.function_id == fn.id
        ).order_by(FunctionVersion.created_at.desc())
        versions = (await session.execute(versions_q)).scalars().all()
        versions_count = len(versions)
        latest_version = versions[0].version if versions else None

        # Get monetization
        monet = (await session.execute(
            select(FunctionMonetization).where(
                FunctionMonetization.function_id == fn.id
            )
        )).scalars().first()

        price_per_second = float(monet.price_per_second_tokens or 0) / 1000 if monet else 0.0
        price_fixed = float(monet.price_fixed_tokens or 0) / 1000 if monet else 0.0
        creator_share_pct = int(monet.creator_share_pct or 70) if monet else 70

        # Get liquidity
        liq = (await session.execute(
            select(FunctionLiquidity).where(
                FunctionLiquidity.function_id == fn.id
            )
        )).scalars().first()

        liquidity = MyFunctionLiquidity(
            balance=float(liq.liquidity_balance or 0) if liq else 0.0,
            is_safe=bool(liq.is_refund_safe) if liq else False,
            threshold=float(liq.safety_threshold or 1000) if liq else 1000.0,
        )

        # Get stats directly from runs table
        stats_q = select(
            func.count(Run.id).label("total_runs"),
            func.sum(case((Run.status == "succeeded", 1), else_=0)).label("succeeded"),
            func.sum(case((Run.status == "failed", 1), else_=0)).label("failed"),
            func.coalesce(func.sum(Run.billed_seconds), 0).label("seconds"),
            func.coalesce(
                func.sum(
                    func.cast(Run.billed_tokens, Numeric) *
                    func.coalesce(Run.creator_share_pct_snapshot, 70) / 100
                ), 0
            ).label("tokens"),
        ).where(Run.function_id == fn.id)
        stats_row = (await session.execute(stats_q)).first()

        stats = MyFunctionStats(
            total_runs=int(stats_row.total_runs or 0) if stats_row else 0,
            total_succeeded=int(stats_row.succeeded or 0) if stats_row else 0,
            total_failed=int(stats_row.failed or 0) if stats_row else 0,
            total_seconds_billed=int(stats_row.seconds or 0) if stats_row else 0,
            total_tokens_earned=int(stats_row.tokens or 0) if stats_row else 0,
        )

        items.append(MyFunctionOut(
            id=fn.id,
            namespace=fn.namespace,
            name=fn.name,
            visibility=_normalize_visibility_db_to_api(fn.visibility),
            description=fn.description,
            keywords=list(fn.keywords or []),
            created_at=fn.created_at.isoformat() if fn.created_at else None,
            latest_version=latest_version,
            versions_count=versions_count,
            price_per_second=price_per_second,
            price_fixed=price_fixed,
            creator_share_pct=creator_share_pct,
            stats=stats,
            liquidity=liquidity,
        ))

    # Calculate global stats for entire account (no filters)
    # Count all user functions
    all_funcs_q = select(Function).where(Function.created_by == user.id)
    all_funcs = (await session.execute(all_funcs_q)).scalars().all()
    total_functions = len(all_funcs)
    published_functions = sum(1 for f in all_funcs if f.visibility in ("monetized", "public"))
    private_functions = total_functions - published_functions

    # Aggregate stats across ALL user functions directly from runs table
    all_func_ids = [f.id for f in all_funcs]
    if all_func_ids:
        global_stats_q = select(
            func.count(Run.id).label("runs"),
            func.sum(case((Run.status == "succeeded", 1), else_=0)).label("succeeded"),
            func.sum(case((Run.status == "failed", 1), else_=0)).label("failed"),
            func.coalesce(func.sum(Run.billed_seconds), 0).label("seconds"),
            func.coalesce(
                func.sum(
                    func.cast(Run.billed_tokens, Numeric) *
                    func.coalesce(Run.creator_share_pct_snapshot, 70) / 100
                ), 0
            ).label("tokens"),
        ).where(Run.function_id.in_(all_func_ids))
        gs_row = (await session.execute(global_stats_q)).first()

        global_stats = MyFunctionsGlobalStats(
            total_functions=total_functions,
            published_functions=published_functions,
            private_functions=private_functions,
            total_runs=int(gs_row.runs or 0) if gs_row else 0,
            total_succeeded=int(gs_row.succeeded or 0) if gs_row else 0,
            total_failed=int(gs_row.failed or 0) if gs_row else 0,
            total_seconds_billed=int(gs_row.seconds or 0) if gs_row else 0,
            total_tokens_earned=int(gs_row.tokens or 0) if gs_row else 0,
        )
    else:
        global_stats = MyFunctionsGlobalStats(
            total_functions=0,
            published_functions=0,
            private_functions=0,
        )

    return MyFunctionsPageOut(
        items=items,
        total=total,
        page=page,
        limit=limit,
        global_stats=global_stats,
    )


# =============================================================================
# Stats détaillées d'une fonction (créateur uniquement)
# =============================================================================

class DailyStatOut(BaseModel):
    date: str
    runs_submitted: int = 0
    runs_succeeded: int = 0
    runs_failed: int = 0
    seconds_billed: int = 0
    tokens_creator: int = 0

class FunctionAnalyticsOut(BaseModel):
    function_id: str
    function_name: str
    function_namespace: str
    visibility: str
    # Totals
    total_runs: int = 0
    total_succeeded: int = 0
    total_failed: int = 0
    total_seconds_billed: int = 0
    total_tokens_earned: int = 0
    success_rate: float = 0.0
    # Daily breakdown (last 30 days)
    daily_stats: List[DailyStatOut] = []
    # Pricing info
    price_fixed_tokens: int = 0
    price_per_second_tokens: int = 0
    # Liquidity
    liquidity_balance: float = 0.0
    liquidity_threshold: float = 1000.0
    is_refund_safe: bool = False


@my_functions_router.get("/{function_id}/analytics", response_model=FunctionAnalyticsOut)
async def get_function_analytics(
    function_id: str,
    days: int = Query(30, ge=1, le=365, description="Number of days of history"),
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get detailed analytics for a specific function.
    Only accessible by the function's creator.
    """
    from core import FunctionMonetization, FunctionLiquidity
    from datetime import timedelta, date

    # Get function
    fn = (await session.execute(
        select(Function).where(Function.id == function_id)
    )).scalars().first()

    if not fn:
        raise HTTPException(404, "Function not found")

    # Check ownership
    if fn.created_by != user.id:
        raise HTTPException(403, "You are not the owner of this function")

    # Get monetization
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == fn.id)
    )).scalars().first()

    # Get liquidity
    liq = (await session.execute(
        select(FunctionLiquidity).where(FunctionLiquidity.function_id == fn.id)
    )).scalars().first()

    # Get daily stats for the last N days from runs table
    cutoff = datetime.utcnow() - timedelta(days=days)

    daily_q = select(
        func.date(Run.submitted_at).label("day"),
        func.count(Run.id).label("runs_submitted"),
        func.sum(case((Run.status == "succeeded", 1), else_=0)).label("runs_succeeded"),
        func.sum(case((Run.status == "failed", 1), else_=0)).label("runs_failed"),
        func.coalesce(func.sum(Run.billed_seconds), 0).label("seconds_billed"),
        func.coalesce(
            func.sum(
                func.cast(Run.billed_tokens, Numeric) *
                func.coalesce(Run.creator_share_pct_snapshot, 70) / 100
            ), 0
        ).label("tokens_creator"),
    ).where(
        Run.function_id == fn.id,
        Run.submitted_at >= cutoff
    ).group_by(func.date(Run.submitted_at)).order_by(func.date(Run.submitted_at).asc())

    daily_rows = (await session.execute(daily_q)).all()

    daily_stats = [
        DailyStatOut(
            date=row.day.isoformat() if hasattr(row.day, 'isoformat') else str(row.day),
            runs_submitted=int(row.runs_submitted or 0),
            runs_succeeded=int(row.runs_succeeded or 0),
            runs_failed=int(row.runs_failed or 0),
            seconds_billed=int(row.seconds_billed or 0),
            tokens_creator=int(row.tokens_creator or 0),
        )
        for row in daily_rows
    ]

    # Calculate totals from all-time stats directly from runs table
    totals_q = select(
        func.count(Run.id).label("total_runs"),
        func.sum(case((Run.status == "succeeded", 1), else_=0)).label("succeeded"),
        func.sum(case((Run.status == "failed", 1), else_=0)).label("failed"),
        func.coalesce(func.sum(Run.billed_seconds), 0).label("seconds"),
        func.coalesce(
            func.sum(
                func.cast(Run.billed_tokens, Numeric) *
                func.coalesce(Run.creator_share_pct_snapshot, 70) / 100
            ), 0
        ).label("tokens"),
    ).where(Run.function_id == fn.id)

    totals = (await session.execute(totals_q)).first()

    total_runs = int(totals.total_runs or 0) if totals else 0
    total_succeeded = int(totals.succeeded or 0) if totals else 0
    total_failed = int(totals.failed or 0) if totals else 0
    success_rate = (total_succeeded / total_runs * 100) if total_runs > 0 else 0.0

    return FunctionAnalyticsOut(
        function_id=fn.id,
        function_name=fn.name,
        function_namespace=fn.namespace,
        visibility=_normalize_visibility_db_to_api(fn.visibility),
        total_runs=total_runs,
        total_succeeded=total_succeeded,
        total_failed=total_failed,
        total_seconds_billed=int(totals.seconds or 0) if totals else 0,
        total_tokens_earned=int(totals.tokens or 0) if totals else 0,
        success_rate=round(success_rate, 2),
        daily_stats=daily_stats,
        price_fixed_tokens=int(monet.price_fixed_tokens or 0) if monet else 0,
        price_per_second_tokens=int(monet.price_per_second_tokens or 0) if monet else 0,
        liquidity_balance=float(liq.liquidity_balance or 0) if liq else 0.0,
        liquidity_threshold=float(liq.safety_threshold or 1000) if liq else 1000.0,
        is_refund_safe=bool(liq.is_refund_safe) if liq else False,
    )

