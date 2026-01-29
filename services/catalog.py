# services/catalog.py
from __future__ import annotations
import re
import asyncio
import logging
from datetime import timedelta, datetime, time as dt_time
from typing import Optional, List, Dict, Any, Union, Annotated, Literal

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, and_, or_, case, cast, String, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

# Core / Models / Helpers
from core import (
    get_session, utcnow, SessionLocal,
    User, UserProfile,
    Function, FunctionVersion, FunctionMonetization, FunctionRating, DailyFunctionStats,
    FunctionTrendingCache,
    _normalize_visibility_db_to_api,
)

# Cache refresh configuration
CACHE_STALE_HOURS_24H = 24   # Consider 24h cache stale after 24 hours
CACHE_STALE_HOURS_7D = 168   # Consider 7d cache stale after 7 days (168 hours)
_cache_refresh_lock = asyncio.Lock()
_scheduler_task: Optional[asyncio.Task] = None

router = APIRouter(prefix="/catalog", tags=["catalog"])


# ==============================================================================
# Pydantic I/O
# ==============================================================================

class MonetizationOut(BaseModel):
    price_fixed_tokens: float | None = None
    price_per_second_tokens: float | None = None
    creator_share_pct: int | None = None
    platform_share_pct: int | None = None
    # Dynamic pricing fields
    pricing_mode: str = "fixed"
    pricing_summary: str | None = None
    pricing_description: str | None = None

class StatsWindowOut(BaseModel):
    days: int
    views: int = 0
    runs_succeeded: int = 0
    rating_count: int = 0
    rating_avg: float | None = None
    score: float | None = None  # seulement pour /trending

# ➜ On ajoute un discriminateur 'kind' pour signaler le type d'item.
class FunctionCardOut(BaseModel):
    kind: Literal["function"] = "function"
    id: str
    slug: str                 # "namespace-with-dashes-name"
    namespace: str
    name: str
    visibility: str           # "public" | "private" (normalisé)
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    created_at: str
    monetization: Optional[MonetizationOut] = None
    rating_count_all: int = 0
    rating_avg_all: float | None = None
    stats_recent: Optional[StatsWindowOut] = None

class ProfileCardOut(BaseModel):
    kind: Literal["profile"] = "profile"
    user_id: str
    username: str
    display_name: Optional[str] = None
    bio: Optional[str] = None
    avatar_file_id: Optional[str] = None
    followers_count: int = 0
    following_count: int = 0
    functions_monetized_count: int = 0
    created_at: str

SearchItemOut = Annotated[Union[FunctionCardOut, ProfileCardOut], Field(discriminator="kind")]

class SearchResponse(BaseModel):
    q: str
    limit: int
    offset: int
    next_offset: Optional[int] = None
    items: List[SearchItemOut]

class TrendingResponse(BaseModel):
    days: int
    limit: int
    offset: int
    next_offset: Optional[int] = None
    items: List[FunctionCardOut]


# ==============================================================================
# Helpers
# ==============================================================================

def _slug_from(ns: str, name: str) -> str:
    return f"{(ns or '').replace(':','-')}-{name}"

def _clean_q(q: str) -> List[str]:
    # Découpe en tokens alphanum, min 2 chars, lowercased, uniques
    toks = re.findall(r"[A-Za-z0-9_\.]+", (q or "").lower())
    toks = [t for t in toks if len(t) >= 2]
    # dédoublonne en gardant l'ordre
    seen, out = set(), []
    for t in toks:
        if t not in seen:
            seen.add(t); out.append(t)
    return out

def _monet_out(fm: Optional[FunctionMonetization]) -> Optional[MonetizationOut]:
    if not fm:
        return None
    return MonetizationOut(
        price_fixed_tokens=float(fm.price_fixed_tokens) if fm.price_fixed_tokens is not None else None,
        price_per_second_tokens=float(fm.price_per_second_tokens) if fm.price_per_second_tokens is not None else None,
        creator_share_pct=fm.creator_share_pct,
        platform_share_pct=fm.platform_share_pct,
        # Dynamic pricing fields
        pricing_mode=fm.pricing_mode or "fixed",
        pricing_summary=fm.pricing_summary,
        pricing_description=fm.pricing_description,
    )


# ==============================================================================
# /catalog/search — recherche unifiée fonctions ET profils
#   - La recherche se fait simultanément sur les fonctions ET les utilisateurs
#   - Plus besoin de @ pour chercher un utilisateur
#   - Les résultats sont mélangés par pertinence
# ==============================================================================

@router.get("/search", response_model=SearchResponse)
async def search_functions(
    q: Optional[str] = Query(
        None,
        min_length=0,
        description="Recherche unifiée : fonctions et utilisateurs"
    ),
    keyword: Optional[str] = Query(
        None,
        min_length=2,
        description="Filtre par mot-clé (dans keywords[]), ex: ai | utils | finance"
    ),
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    """
    Recherche unifiée fonctions ET profils :
    - q vide               -> ALL (toutes fonctions 'monetized', paginées)
    - q non vide           -> recherche SIMULTANÉE dans fonctions ET profils
        * Fonctions: tokens AND sur name/keywords
        * Profils: username OU display_name match
    - keyword=... (fonctions uniquement)
        * filtre par mot-clé exact dans keywords[], insensible à la casse
    - Les profils matchants apparaissent en premier (max 3), puis les fonctions
    """
    q_raw = (q or "").strip()
    tokens = _clean_q(q_raw)

    # Si pas de recherche textuelle, retourne uniquement les fonctions
    if not tokens:
        return await _search_functions_only(q_raw, keyword, limit, offset, session)

    # ---------- RECHERCHE UNIFIÉE ----------
    # On va chercher les profils ET les fonctions en parallèle

    # Limite pour les profils (on en prend peu pour ne pas noyer les fonctions)
    profile_limit = 3 if offset == 0 else 0  # Profils uniquement sur la 1ère page

    items: List[SearchItemOut] = []

    # ---------- 1. RECHERCHE PROFILS ----------
    if profile_limit > 0 and not keyword:  # Pas de profils si filtre keyword actif
        # Construire le pattern de recherche sécurisé pour les profils
        # On utilise le premier token pour le matching principal
        first_token = tokens[0]

        username_lc = func.lower(User.username)
        display_name_lc = func.lower(UserProfile.display_name)

        # Filtre: username ou display_name contient le token
        profile_filters = [
            User.username.isnot(None),
            or_(
                username_lc.like(func.concat("%", first_token, "%")),
                display_name_lc.like(func.concat("%", first_token, "%")),
            )
        ]

        # nombre de fonctions monétisées par auteur (corrélée)
        fn_cnt = (
            select(func.count(Function.id))
            .where(Function.created_by == User.id, Function.visibility == "monetized")
            .correlate(User)
            .scalar_subquery()
        )

        # Score de pertinence pour le tri
        # - Exact match sur username = priorité maximale
        # - Prefix match sur username = haute priorité
        # - Match sur display_name = priorité normale
        relevance_score = case(
            (username_lc == first_token, 100),  # exact match
            (username_lc.like(func.concat(first_token, "%")), 50),  # prefix match
            else_=10  # substring/display_name match
        )

        profile_stmt = (
            select(
                User,
                UserProfile,
                fn_cnt.label("fn_cnt"),
                relevance_score.label("relevance"),
            )
            .join(UserProfile, UserProfile.user_id == User.id, isouter=True)
            .where(and_(*profile_filters))
            .order_by(
                relevance_score.desc(),
                fn_cnt.desc(),  # Utilisateurs avec plus de fonctions en premier
                username_lc.asc(),
            )
            .limit(profile_limit)
        )

        profile_rows = (await session.execute(profile_stmt)).all()

        for row in profile_rows:
            u: User = row[0]
            up: UserProfile | None = row[1]
            cnt = int(row[2] or 0)
            items.append(ProfileCardOut(
                user_id=u.id,
                username=u.username or "",
                display_name=(up.display_name if up else None),
                bio=(up.bio if up else None),
                avatar_file_id=(up.avatar_file_id if up else None),
                followers_count=int(up.followers_count if up and up.followers_count is not None else 0),
                following_count=int(up.following_count if up and up.following_count is not None else 0),
                functions_monetized_count=cnt,
                created_at=u.created_at.isoformat(),
            ))

    # ---------- 2. RECHERCHE FONCTIONS ----------
    # Ajuster la limite pour les fonctions (moins si on a des profils)
    profiles_found = len(items)
    fn_limit = limit - profiles_found
    fn_offset = max(0, offset - profiles_found) if offset > 0 else 0

    if fn_limit > 0:
        fn_items, fn_has_more = await _search_functions_internal(
            tokens, keyword, fn_limit, fn_offset, session
        )
        items.extend(fn_items)

        # Calculer next_offset
        total_returned = len(items)
        if fn_has_more:
            next_offset = offset + total_returned
        else:
            next_offset = None
    else:
        next_offset = offset + profiles_found if profiles_found == limit else None

    return SearchResponse(q=q_raw, limit=limit, offset=offset, next_offset=next_offset, items=items)


async def _search_functions_only(
    q_raw: str,
    keyword: Optional[str],
    limit: int,
    offset: int,
    session: AsyncSession,
) -> SearchResponse:
    """Recherche fonctions uniquement (quand q est vide)."""
    tokens = _clean_q(q_raw)
    fn_items, fn_has_more = await _search_functions_internal(tokens, keyword, limit, offset, session)
    next_offset = offset + len(fn_items) if fn_has_more else None
    return SearchResponse(q=q_raw, limit=limit, offset=offset, next_offset=next_offset, items=fn_items)


async def _search_functions_internal(
    tokens: List[str],
    keyword: Optional[str],
    limit: int,
    offset: int,
    session: AsyncSession,
) -> tuple[List[FunctionCardOut], bool]:
    """
    Recherche interne des fonctions.
    Retourne (items, has_more).
    """
    base_filters = [Function.visibility == "monetized"]

    # On aura besoin d'une version texte (lower) des keywords JSON pour LIKE
    # Works on PostgreSQL (jsonb::text) comme sur SQLite (JSON1 renvoie une string).
    kw_text_lc = func.coalesce(func.lower(cast(Function.keywords, String)), "")

    # Filtre catégorie par mot-clé exact (param keyword=...)
    # On utilise une approche textuelle compatible JSON et JSONB:
    # cast en text puis LIKE sur l'élément exact (ex: '"utilities"')
    if keyword:
        kw_ci = keyword.strip().lower()
        # Utiliser func.concat pour éviter l'injection SQL
        base_filters.append(kw_text_lc.like(func.concat("%\"", kw_ci, "\"%")))

    # Filtre texte libre (si q fourni) :
    #   AND sur tokens, chaque token doit matcher:
    #      - name ILIKE '%tok%'  OU
    #      - keywords contiennent l'élément EXACT "tok" (insensible à la casse)
    name_lc = func.lower(Function.name)
    if tokens:
        for t in tokens:
            t_lc = t.lower()
            token_clause = or_(
                name_lc.like(func.concat("%", t_lc, "%")),
                kw_text_lc.like(func.concat("%\"", t_lc, "\"%")),  # élément exact dans le tableau JSON
            )
            base_filters.append(token_clause)

    # Agrégat notes "all time"
    ragg = (
        select(
            FunctionRating.function_id.label("fid"),
            func.count(FunctionRating.id).label("r_count_all"),
            func.avg(FunctionRating.rating).label("r_avg_all"),
        )
        .group_by(FunctionRating.function_id)
        .subquery("ragg")
    )

    # Requête principale
    stmt = (
        select(
            Function,
            FunctionMonetization,
            ragg.c.r_count_all,
            ragg.c.r_avg_all,
        )
        .join(FunctionMonetization, FunctionMonetization.function_id == Function.id, isouter=True)
        .join(ragg, ragg.c.fid == Function.id, isouter=True)
        .where(and_(*base_filters))
    )

    # Tri :
    #   - Si recherche: boost si le nom commence par le 1er token
    #   - + boost si le 1er token est présent comme élément exact dans keywords
    #   - puis récence & alpha
    if tokens:
        first = tokens[0].lower()
        stmt = stmt.order_by(
            case((name_lc.like(func.concat(first, "%")), 1), else_=0).desc(),
            case((kw_text_lc.like(func.concat("%\"", first, "\"%")), 1), else_=0).desc(),
            Function.created_at.desc(),
            Function.name.asc(),
        )
    else:
        stmt = stmt.order_by(Function.created_at.desc(), Function.name.asc())

    stmt = stmt.offset(offset).limit(limit + 1)

    rows = (await session.execute(stmt)).all()

    items_fns: List[FunctionCardOut] = []
    for row in rows[:limit]:
        f: Function = row[0]
        fm: Optional[FunctionMonetization] = row[1]
        r_count_all = int(row[2] or 0)
        r_avg_all = float(row[3]) if row[3] is not None else None

        items_fns.append(FunctionCardOut(
            id=f.id,
            slug=_slug_from(f.namespace, f.name),
            namespace=f.namespace,
            name=f.name,
            visibility=_normalize_visibility_db_to_api(f.visibility),
            description=f.description,
            keywords=list(f.keywords or []),
            created_at=f.created_at.isoformat(),
            monetization=_monet_out(fm),
            rating_count_all=r_count_all,
            rating_avg_all=r_avg_all,
            stats_recent=None,
        ))

    has_more = len(rows) > limit
    return items_fns, has_more


# ==============================================================================
# /catalog/trending — fonctions tendances (fenêtre mobile)
# ==============================================================================

@router.get("/trending", response_model=TrendingResponse)
async def trending_functions(
    days: int = Query(7, ge=1, le=60, description="Fenêtre de calcul des tendances"),
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    since = utcnow() - timedelta(days=int(days))

    # Agrégat 𝚆 jours sur DailyFunctionStats
    sagg = (
        select(
            DailyFunctionStats.function_id.label("fid"),
            func.coalesce(func.sum(DailyFunctionStats.views), 0).label("v"),
            func.coalesce(func.sum(DailyFunctionStats.runs_succeeded), 0).label("rs"),
            func.coalesce(func.sum(DailyFunctionStats.rating_sum), 0).label("r_sum"),
            func.coalesce(func.sum(DailyFunctionStats.rating_count), 0).label("r_cnt"),
        )
        .where(DailyFunctionStats.day >= since)
        .group_by(DailyFunctionStats.function_id)
        .subquery("sagg")
    )

    # Score « simple et efficace »
    #   score = 1*views + 5*runs_succeeded + 2*rating_count + 3*avg_rating
    rating_avg = (sagg.c.r_sum / func.nullif(sagg.c.r_cnt, 0))
    score_expr = (
        func.coalesce(sagg.c.v, 0)
        + 5 * func.coalesce(sagg.c.rs, 0)
        + 2 * func.coalesce(sagg.c.r_cnt, 0)
        + 3 * func.coalesce(rating_avg, 0.0)
    )

    # Agrégat notes « all time » (pour les cartes)
    ragg = (
        select(
            FunctionRating.function_id.label("fid"),
            func.count(FunctionRating.id).label("r_count_all"),
            func.avg(FunctionRating.rating).label("r_avg_all"),
        )
        .group_by(FunctionRating.function_id)
        .subquery("ragg_all")
    )

    stmt = (
        select(
            Function,
            FunctionMonetization,
            sagg.c.v, sagg.c.rs, sagg.c.r_sum, sagg.c.r_cnt,
            score_expr.label("score"),
            ragg.c.r_count_all, ragg.c.r_avg_all,
        )
        .join(sagg, sagg.c.fid == Function.id, isouter=True)
        .join(FunctionMonetization, FunctionMonetization.function_id == Function.id, isouter=True)
        .join(ragg, ragg.c.fid == Function.id, isouter=True)
        .where(Function.visibility == "monetized")
        .order_by(func.coalesce(score_expr, 0).desc(), Function.created_at.desc())
        .offset(offset)
        .limit(limit + 1)
    )

    rows = (await session.execute(stmt)).all()

    items: List[FunctionCardOut] = []
    for row in rows[:limit]:
        f: Function = row[0]
        fm: Optional[FunctionMonetization] = row[1]
        v = int(row[2] or 0)
        rs = int(row[3] or 0)
        r_sum = int(row[4] or 0)
        r_cnt = int(row[5] or 0)
        score = float(row[6] or 0.0)
        r_count_all = int(row[7] or 0)
        r_avg_all = float(row[8]) if row[8] is not None else None

        rating_avg_recent = (r_sum / r_cnt) if r_cnt > 0 else None

        items.append(FunctionCardOut(
            id=f.id,
            slug=_slug_from(f.namespace, f.name),
            namespace=f.namespace,
            name=f.name,
            visibility=_normalize_visibility_db_to_api(f.visibility),
            description=f.description,
            keywords=list(f.keywords or []),
            created_at=f.created_at.isoformat(),
            monetization=_monet_out(fm),
            rating_count_all=r_count_all,
            rating_avg_all=r_avg_all,
            stats_recent=StatsWindowOut(
                days=days,
                views=v,
                runs_succeeded=rs,
                rating_count=r_cnt,
                rating_avg=rating_avg_recent if rating_avg_recent is not None else None,
                score=score,
            ),
        ))

    next_offset = offset + len(items) if len(rows) > limit else None
    return TrendingResponse(days=days, limit=limit, offset=offset, next_offset=next_offset, items=items)


# ==============================================================================
# TRENDING CACHE SYSTEM
# ==============================================================================

async def _compute_and_cache_trending(session: AsyncSession) -> None:
    """
    Calcule les scores de trending pour 24h et 7d et met à jour le cache.
    Called by the scheduler at midnight and on startup if stale.
    """
    now = utcnow()
    since_24h = now - timedelta(days=1)
    since_7d = now - timedelta(days=7)

    # 1) Agrégat 24h
    agg_24h = (
        select(
            DailyFunctionStats.function_id.label("fid"),
            func.coalesce(func.sum(DailyFunctionStats.views), 0).label("views"),
            func.coalesce(func.sum(DailyFunctionStats.runs_succeeded), 0).label("runs"),
            func.coalesce(func.sum(DailyFunctionStats.rating_sum), 0).label("r_sum"),
            func.coalesce(func.sum(DailyFunctionStats.rating_count), 0).label("r_cnt"),
        )
        .where(DailyFunctionStats.day >= since_24h)
        .group_by(DailyFunctionStats.function_id)
        .subquery("agg_24h")
    )

    # 2) Agrégat 7d
    agg_7d = (
        select(
            DailyFunctionStats.function_id.label("fid"),
            func.coalesce(func.sum(DailyFunctionStats.views), 0).label("views"),
            func.coalesce(func.sum(DailyFunctionStats.runs_succeeded), 0).label("runs"),
            func.coalesce(func.sum(DailyFunctionStats.rating_sum), 0).label("r_sum"),
            func.coalesce(func.sum(DailyFunctionStats.rating_count), 0).label("r_cnt"),
        )
        .where(DailyFunctionStats.day >= since_7d)
        .group_by(DailyFunctionStats.function_id)
        .subquery("agg_7d")
    )

    # 3) Score formula: views + 5*runs + 2*rating_count + 3*avg_rating
    def score_expr(agg):
        rating_avg = agg.c.r_sum / func.nullif(agg.c.r_cnt, 0)
        return (
            func.coalesce(agg.c.views, 0)
            + 5 * func.coalesce(agg.c.runs, 0)
            + 2 * func.coalesce(agg.c.r_cnt, 0)
            + 3 * func.coalesce(rating_avg, 0.0)
        )

    # 4) Récupère toutes les fonctions monetized avec leurs métriques
    stmt = (
        select(
            Function.id,
            # 24h metrics
            func.coalesce(agg_24h.c.views, 0).label("v24"),
            func.coalesce(agg_24h.c.runs, 0).label("r24"),
            func.coalesce(agg_24h.c.r_cnt, 0).label("rc24"),
            case(
                (agg_24h.c.r_cnt > 0, agg_24h.c.r_sum / agg_24h.c.r_cnt),
                else_=None
            ).label("ra24"),
            score_expr(agg_24h).label("s24"),
            # 7d metrics
            func.coalesce(agg_7d.c.views, 0).label("v7"),
            func.coalesce(agg_7d.c.runs, 0).label("r7"),
            func.coalesce(agg_7d.c.r_cnt, 0).label("rc7"),
            case(
                (agg_7d.c.r_cnt > 0, agg_7d.c.r_sum / agg_7d.c.r_cnt),
                else_=None
            ).label("ra7"),
            score_expr(agg_7d).label("s7"),
        )
        .join(agg_24h, agg_24h.c.fid == Function.id, isouter=True)
        .join(agg_7d, agg_7d.c.fid == Function.id, isouter=True)
        .where(Function.visibility == "monetized")
    )

    rows = (await session.execute(stmt)).all()

    if not rows:
        logger.info("No monetized functions found, cache not updated")
        return

    # 5) Calculer les rangs (tri par score décroissant)
    data_24h = sorted(
        [(r[0], float(r[5] or 0)) for r in rows],
        key=lambda x: x[1],
        reverse=True
    )
    data_7d = sorted(
        [(r[0], float(r[10] or 0)) for r in rows],
        key=lambda x: x[1],
        reverse=True
    )

    rank_24h_map = {fid: idx + 1 for idx, (fid, _) in enumerate(data_24h)}
    rank_7d_map = {fid: idx + 1 for idx, (fid, _) in enumerate(data_7d)}

    # 6) Upsert dans le cache
    for row in rows:
        fid = row[0]
        values = {
            "function_id": fid,
            "views_24h": int(row[1] or 0),
            "runs_24h": int(row[2] or 0),
            "rating_count_24h": int(row[3] or 0),
            "rating_avg_24h": float(row[4]) if row[4] is not None else None,
            "score_24h": float(row[5] or 0),
            "views_7d": int(row[6] or 0),
            "runs_7d": int(row[7] or 0),
            "rating_count_7d": int(row[8] or 0),
            "rating_avg_7d": float(row[9]) if row[9] is not None else None,
            "score_7d": float(row[10] or 0),
            "rank_24h": rank_24h_map.get(fid, 0),
            "rank_7d": rank_7d_map.get(fid, 0),
            "computed_at": now,
        }

        # PostgreSQL upsert
        insert_stmt = pg_insert(FunctionTrendingCache).values(**values)
        upsert_stmt = insert_stmt.on_conflict_do_update(
            index_elements=["function_id"],
            set_={k: v for k, v in values.items() if k != "function_id"}
        )
        await session.execute(upsert_stmt)

    await session.commit()
    logger.info("Trending cache computation completed")


@router.get("/trending/cached", response_model=TrendingResponse)
async def trending_cached(
    days: int = Query(7, ge=1, le=7, description="1 for 24h, 7 for 7 days"),
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    """
    Returns trending functions from pre-computed cache.
    Much faster than computing on-the-fly.
    Cache is refreshed automatically at midnight by the scheduler.
    Falls back to live computation if cache is empty.
    """
    # Determine which score/rank to use
    is_24h = days == 1
    score_col = FunctionTrendingCache.score_24h if is_24h else FunctionTrendingCache.score_7d
    rank_col = FunctionTrendingCache.rank_24h if is_24h else FunctionTrendingCache.rank_7d

    # Agrégat notes « all time »
    ragg = (
        select(
            FunctionRating.function_id.label("fid"),
            func.count(FunctionRating.id).label("r_count_all"),
            func.avg(FunctionRating.rating).label("r_avg_all"),
        )
        .group_by(FunctionRating.function_id)
        .subquery("ragg_all")
    )

    # Query from cache
    stmt = (
        select(
            Function,
            FunctionMonetization,
            FunctionTrendingCache,
            ragg.c.r_count_all,
            ragg.c.r_avg_all,
        )
        .join(FunctionTrendingCache, FunctionTrendingCache.function_id == Function.id)
        .join(FunctionMonetization, FunctionMonetization.function_id == Function.id, isouter=True)
        .join(ragg, ragg.c.fid == Function.id, isouter=True)
        .where(Function.visibility == "monetized")
        .order_by(rank_col.asc())
        .offset(offset)
        .limit(limit + 1)
    )

    rows = (await session.execute(stmt)).all()

    # If cache is empty, fall back to live computation
    if not rows and offset == 0:
        return await trending_functions(days=days, limit=limit, offset=offset, session=session)

    items: List[FunctionCardOut] = []
    for row in rows[:limit]:
        f: Function = row[0]
        fm: Optional[FunctionMonetization] = row[1]
        cache: FunctionTrendingCache = row[2]
        r_count_all = int(row[3] or 0)
        r_avg_all = float(row[4]) if row[4] is not None else None

        if is_24h:
            v, rs, r_cnt = cache.views_24h, cache.runs_24h, cache.rating_count_24h
            rating_avg_recent = float(cache.rating_avg_24h) if cache.rating_avg_24h else None
            score = float(cache.score_24h)
        else:
            v, rs, r_cnt = cache.views_7d, cache.runs_7d, cache.rating_count_7d
            rating_avg_recent = float(cache.rating_avg_7d) if cache.rating_avg_7d else None
            score = float(cache.score_7d)

        items.append(FunctionCardOut(
            id=f.id,
            slug=_slug_from(f.namespace, f.name),
            namespace=f.namespace,
            name=f.name,
            visibility=_normalize_visibility_db_to_api(f.visibility),
            description=f.description,
            keywords=list(f.keywords or []),
            created_at=f.created_at.isoformat(),
            monetization=_monet_out(fm),
            rating_count_all=r_count_all,
            rating_avg_all=r_avg_all,
            stats_recent=StatsWindowOut(
                days=days,
                views=v,
                runs_succeeded=rs,
                rating_count=r_cnt,
                rating_avg=rating_avg_recent,
                score=score,
            ),
        ))

    next_offset = offset + len(items) if len(rows) > limit else None
    return TrendingResponse(days=days, limit=limit, offset=offset, next_offset=next_offset, items=items)


@router.post("/trending/refresh")
async def refresh_trending_cache_endpoint(
    session: AsyncSession = Depends(get_session),
):
    """
    Force refresh of the trending cache.
    Admin endpoint - can be called manually if needed.
    """
    await _compute_and_cache_trending(session)
    return {"status": "ok", "message": "Trending cache refreshed"}


# ==============================================================================
# TRENDING CACHE SCHEDULER
# Runs automatically at midnight server time + on startup if stale
# ==============================================================================

async def _get_cache_computed_at() -> Optional[datetime]:
    """Get the most recent computed_at from the cache."""
    async with SessionLocal() as session:
        stmt = select(func.max(FunctionTrendingCache.computed_at))
        result = await session.execute(stmt)
        return result.scalar()


async def _is_cache_stale() -> bool:
    """
    Check if cache needs refresh based on computed_at.
    Returns True if:
    - Cache has never been computed
    - Cache is older than 24 hours (for daily refresh)
    """
    computed_at = await _get_cache_computed_at()

    if computed_at is None:
        logger.info("Trending cache: never computed, needs refresh")
        return True

    now = utcnow()
    # Make computed_at timezone-aware if it isn't
    if computed_at.tzinfo is None:
        from datetime import timezone
        computed_at = computed_at.replace(tzinfo=timezone.utc)

    age_hours = (now - computed_at).total_seconds() / 3600

    if age_hours >= CACHE_STALE_HOURS_24H:
        logger.info(f"Trending cache: stale ({age_hours:.1f}h old), needs refresh")
        return True

    logger.info(f"Trending cache: fresh ({age_hours:.1f}h old)")
    return False


def _seconds_until_midnight() -> float:
    """Calculate seconds until next midnight (server local time)."""
    now = datetime.now()
    # Next midnight
    tomorrow = now.date() + timedelta(days=1)
    midnight = datetime.combine(tomorrow, dt_time.min)
    delta = (midnight - now).total_seconds()
    return max(delta, 0)


async def _refresh_cache_safe() -> None:
    """Refresh cache with lock and error handling."""
    if _cache_refresh_lock.locked():
        logger.info("Trending cache refresh already in progress, skipping")
        return

    async with _cache_refresh_lock:
        try:
            logger.info("Starting trending cache refresh...")
            async with SessionLocal() as session:
                await _compute_and_cache_trending(session)
            logger.info("Trending cache refresh completed successfully")
        except Exception as e:
            logger.error(f"Failed to refresh trending cache: {e}", exc_info=True)


async def _midnight_scheduler_loop() -> None:
    """
    Background task that refreshes the cache at midnight every day.
    This runs indefinitely until cancelled.
    """
    while True:
        try:
            # Calculate time until next midnight
            sleep_seconds = _seconds_until_midnight()
            logger.info(f"Trending scheduler: next refresh in {sleep_seconds/3600:.1f} hours (at midnight)")

            # Wait until midnight
            await asyncio.sleep(sleep_seconds)

            # Refresh the cache
            await _refresh_cache_safe()

            # Small delay to ensure we don't run twice at midnight
            await asyncio.sleep(60)

        except asyncio.CancelledError:
            logger.info("Trending scheduler: shutting down")
            break
        except Exception as e:
            logger.error(f"Trending scheduler error: {e}", exc_info=True)
            # Wait a bit before retrying
            await asyncio.sleep(300)


async def start_trending_scheduler() -> None:
    """
    Start the trending cache scheduler.
    Called from main.py lifespan on startup.

    1. Check if cache is stale and refresh if needed
    2. Start background task for midnight refresh
    """
    global _scheduler_task

    logger.info("Starting trending cache scheduler...")

    # Check and refresh on startup if stale
    if await _is_cache_stale():
        await _refresh_cache_safe()

    # Start the midnight scheduler loop
    _scheduler_task = asyncio.create_task(_midnight_scheduler_loop())
    logger.info("Trending cache scheduler started")


async def stop_trending_scheduler() -> None:
    """
    Stop the trending cache scheduler.
    Called from main.py lifespan on shutdown.
    """
    global _scheduler_task

    if _scheduler_task and not _scheduler_task.done():
        logger.info("Stopping trending cache scheduler...")
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass
        _scheduler_task = None
        logger.info("Trending cache scheduler stopped")


# ==============================================================================
# Export pour main.py
# ==============================================================================
# Dans main.py lifespan, ajoute :
#   from services.catalog import start_trending_scheduler, stop_trending_scheduler
#
#   async def lifespan(app):
#       ...
#       await start_trending_scheduler()
#       yield
#       await stop_trending_scheduler()
