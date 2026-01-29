# services/favorites_api.py
"""
API endpoints for user favorites (bookmarked functions).
"""
from __future__ import annotations
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, delete, and_
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    get_session, utcnow,
    User, Function, FunctionMonetization, FunctionRating, FunctionFavorite,
    dep_jwt_user, _normalize_visibility_db_to_api,
)

router = APIRouter(prefix="/favorites", tags=["favorites"])


# ==============================================================================
# Pydantic I/O
# ==============================================================================

class MonetizationOut(BaseModel):
    price_fixed_tokens: float | None = None
    price_per_second_tokens: float | None = None
    creator_share_pct: int | None = None
    platform_share_pct: int | None = None
    pricing_mode: str | None = None
    pricing_summary: str | None = None


class FavoriteItemOut(BaseModel):
    id: str
    slug: str
    namespace: str
    name: str
    visibility: str
    description: Optional[str] = None
    keywords: List[str] = []
    created_at: str
    favorited_at: str
    monetization: Optional[MonetizationOut] = None
    rating_count_all: int = 0
    rating_avg_all: float | None = None
    icon_url: Optional[str] = None


class FavoritesListResponse(BaseModel):
    limit: int
    offset: int
    total: int
    next_offset: Optional[int] = None
    items: List[FavoriteItemOut]


class FavoriteToggleResponse(BaseModel):
    is_favorite: bool
    function_id: str


class FavoriteStatusResponse(BaseModel):
    is_favorite: bool


class FavoriteIdsResponse(BaseModel):
    """Liste des IDs de fonctions en favori pour l'utilisateur courant"""
    function_ids: List[str]


# ==============================================================================
# Helpers
# ==============================================================================

def _slug_from(ns: str, name: str) -> str:
    return f"{(ns or '').replace(':', '-')}-{name}"


def _monet_out(fm: Optional[FunctionMonetization]) -> Optional[MonetizationOut]:
    if not fm:
        return None
    return MonetizationOut(
        price_fixed_tokens=float(fm.price_fixed_tokens) if fm.price_fixed_tokens is not None else None,
        price_per_second_tokens=float(fm.price_per_second_tokens) if fm.price_per_second_tokens is not None else None,
        creator_share_pct=fm.creator_share_pct,
        platform_share_pct=fm.platform_share_pct,
        pricing_mode=fm.pricing_mode,
        pricing_summary=fm.pricing_summary,
    )


# ==============================================================================
# Endpoints
# ==============================================================================

@router.get("", response_model=FavoritesListResponse)
async def list_favorites(
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    me: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    List all favorites for the current user.
    Returns functions sorted by when they were favorited (most recent first).
    """
    # Count total
    count_stmt = select(func.count()).select_from(FunctionFavorite).where(
        FunctionFavorite.user_id == me.id
    )
    total = (await session.execute(count_stmt)).scalar() or 0

    # Ratings aggregation
    ragg = (
        select(
            FunctionRating.function_id.label("fid"),
            func.count(FunctionRating.id).label("r_count_all"),
            func.avg(FunctionRating.rating).label("r_avg_all"),
        )
        .group_by(FunctionRating.function_id)
        .subquery("ragg")
    )

    # Main query
    stmt = (
        select(
            Function,
            FunctionMonetization,
            FunctionFavorite.created_at.label("favorited_at"),
            ragg.c.r_count_all,
            ragg.c.r_avg_all,
        )
        .join(FunctionFavorite, FunctionFavorite.function_id == Function.id)
        .join(FunctionMonetization, FunctionMonetization.function_id == Function.id, isouter=True)
        .join(ragg, ragg.c.fid == Function.id, isouter=True)
        .where(FunctionFavorite.user_id == me.id)
        .order_by(FunctionFavorite.created_at.desc())
        .offset(offset)
        .limit(limit + 1)
    )

    rows = (await session.execute(stmt)).all()

    items: List[FavoriteItemOut] = []
    for row in rows[:limit]:
        f: Function = row[0]
        fm: Optional[FunctionMonetization] = row[1]
        favorited_at: datetime = row[2]
        r_count_all = int(row[3] or 0)
        r_avg_all = float(row[4]) if row[4] is not None else None

        items.append(FavoriteItemOut(
            id=f.id,
            slug=_slug_from(f.namespace, f.name),
            namespace=f.namespace,
            name=f.name,
            visibility=_normalize_visibility_db_to_api(f.visibility),
            description=f.description,
            keywords=list(f.keywords or []),
            created_at=f.created_at.isoformat(),
            favorited_at=favorited_at.isoformat(),
            monetization=_monet_out(fm),
            rating_count_all=r_count_all,
            rating_avg_all=r_avg_all,
            icon_url=None,  # TODO: add icon support if available
        ))

    next_offset = offset + len(items) if len(rows) > limit else None
    return FavoritesListResponse(
        limit=limit,
        offset=offset,
        total=total,
        next_offset=next_offset,
        items=items,
    )


@router.get("/ids", response_model=FavoriteIdsResponse)
async def get_favorite_ids(
    me: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get list of function IDs that the current user has favorited.
    Useful for frontend to check favorite status of multiple functions at once.
    """
    stmt = select(FunctionFavorite.function_id).where(
        FunctionFavorite.user_id == me.id
    )
    rows = (await session.execute(stmt)).all()
    return FavoriteIdsResponse(function_ids=[r[0] for r in rows])


@router.get("/{function_id}/status", response_model=FavoriteStatusResponse)
async def get_favorite_status(
    function_id: str,
    me: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Check if a function is favorited by the current user.
    """
    stmt = select(FunctionFavorite).where(
        and_(
            FunctionFavorite.user_id == me.id,
            FunctionFavorite.function_id == function_id,
        )
    )
    row = (await session.execute(stmt)).first()
    return FavoriteStatusResponse(is_favorite=row is not None)


@router.post("/{function_id}", response_model=FavoriteToggleResponse)
async def add_favorite(
    function_id: str,
    me: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Add a function to the current user's favorites.
    """
    # Check function exists and is public/monetized
    func_stmt = select(Function).where(Function.id == function_id)
    func_row = (await session.execute(func_stmt)).first()
    if not func_row:
        raise HTTPException(status_code=404, detail="Function not found")

    f: Function = func_row[0]
    if f.visibility not in ("public", "monetized"):
        raise HTTPException(status_code=403, detail="Cannot favorite private functions")

    # Check if already favorited
    existing_stmt = select(FunctionFavorite).where(
        and_(
            FunctionFavorite.user_id == me.id,
            FunctionFavorite.function_id == function_id,
        )
    )
    existing = (await session.execute(existing_stmt)).first()

    if existing:
        # Already favorited
        return FavoriteToggleResponse(is_favorite=True, function_id=function_id)

    # Add to favorites
    fav = FunctionFavorite(
        user_id=me.id,
        function_id=function_id,
        created_at=utcnow(),
    )
    session.add(fav)
    await session.commit()

    return FavoriteToggleResponse(is_favorite=True, function_id=function_id)


@router.delete("/{function_id}", response_model=FavoriteToggleResponse)
async def remove_favorite(
    function_id: str,
    me: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Remove a function from the current user's favorites.
    """
    stmt = delete(FunctionFavorite).where(
        and_(
            FunctionFavorite.user_id == me.id,
            FunctionFavorite.function_id == function_id,
        )
    )
    await session.execute(stmt)
    await session.commit()

    return FavoriteToggleResponse(is_favorite=False, function_id=function_id)


@router.post("/{function_id}/toggle", response_model=FavoriteToggleResponse)
async def toggle_favorite(
    function_id: str,
    me: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Toggle favorite status for a function.
    If favorited, removes it. If not favorited, adds it.
    """
    # Check if already favorited
    existing_stmt = select(FunctionFavorite).where(
        and_(
            FunctionFavorite.user_id == me.id,
            FunctionFavorite.function_id == function_id,
        )
    )
    existing = (await session.execute(existing_stmt)).first()

    if existing:
        # Remove favorite
        stmt = delete(FunctionFavorite).where(
            and_(
                FunctionFavorite.user_id == me.id,
                FunctionFavorite.function_id == function_id,
            )
        )
        await session.execute(stmt)
        await session.commit()
        return FavoriteToggleResponse(is_favorite=False, function_id=function_id)
    else:
        # Check function exists and is public
        func_stmt = select(Function).where(Function.id == function_id)
        func_row = (await session.execute(func_stmt)).first()
        if not func_row:
            raise HTTPException(status_code=404, detail="Function not found")

        f: Function = func_row[0]
        if f.visibility not in ("public", "monetized"):
            raise HTTPException(status_code=403, detail="Cannot favorite private functions")

        # Add favorite
        fav = FunctionFavorite(
            user_id=me.id,
            function_id=function_id,
            created_at=utcnow(),
        )
        session.add(fav)
        await session.commit()
        return FavoriteToggleResponse(is_favorite=True, function_id=function_id)
