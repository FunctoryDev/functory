# services/admin/rate_limits.py
"""
Dashboard admin pour la visibilité des rate limits et quotas.
- Usage des clés API (secondes mensuelles)
- Limites AI par utilisateur/feature
- Alertes actives
- CRUD des limites AI (admin only)
Accès réservé aux admins via le router parent.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel, Field
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, User, ApiKey, UsageLedger, utcnow
from core.models.ai_usage import AIUsageLimit, AIUsageLog, AIUsageAlert
from core.billing import month_window
from .utils import since

router = APIRouter()


# ============================================================================
# Schemas for Limit CRUD
# ============================================================================

class AILimitCreateIn(BaseModel):
    """Schema pour créer une nouvelle limite AI."""
    scope: str = Field(..., description="global, tenant, user, feature")
    tenant_id: Optional[str] = None
    user_id: Optional[str] = None
    feature_key: Optional[str] = None
    limit_type: str = Field(..., description="requests, tokens, cost_usd")
    period: str = Field(..., description="minute, hour, day, week, month, lifetime")
    limit_value: float = Field(..., ge=0)
    alert_threshold_pct: int = Field(80, ge=0, le=100)
    action_on_limit: str = Field("block", description="block, warn, log")
    description: Optional[str] = None
    is_active: bool = True


class AILimitUpdateIn(BaseModel):
    """Schema pour mettre à jour une limite AI existante."""
    limit_value: Optional[float] = Field(None, ge=0)
    alert_threshold_pct: Optional[int] = Field(None, ge=0, le=100)
    action_on_limit: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


# ============================================================================
# Validation helpers
# ============================================================================

VALID_SCOPES = {"global", "tenant", "user", "feature"}
VALID_LIMIT_TYPES = {"requests", "tokens", "cost_usd"}
VALID_PERIODS = {"minute", "hour", "day", "week", "month", "lifetime"}
VALID_ACTIONS = {"block", "warn", "log"}


def _validate_limit_input(
    scope: str,
    limit_type: str,
    period: str,
    action_on_limit: str,
) -> None:
    """Valide les champs d'entrée pour une limite."""
    if scope not in VALID_SCOPES:
        raise HTTPException(400, f"Invalid scope. Must be one of: {VALID_SCOPES}")
    if limit_type not in VALID_LIMIT_TYPES:
        raise HTTPException(400, f"Invalid limit_type. Must be one of: {VALID_LIMIT_TYPES}")
    if period not in VALID_PERIODS:
        raise HTTPException(400, f"Invalid period. Must be one of: {VALID_PERIODS}")
    if action_on_limit not in VALID_ACTIONS:
        raise HTTPException(400, f"Invalid action_on_limit. Must be one of: {VALID_ACTIONS}")


def _limit_to_dict(lim: AIUsageLimit) -> Dict[str, Any]:
    """Convertit une limite en dictionnaire."""
    return {
        "id": lim.id,
        "scope": lim.scope,
        "tenant_id": lim.tenant_id,
        "user_id": lim.user_id,
        "feature_key": lim.feature_key,
        "limit_type": lim.limit_type,
        "period": lim.period,
        "limit_value": float(lim.limit_value),
        "alert_threshold_pct": lim.alert_threshold_pct,
        "action_on_limit": lim.action_on_limit,
        "description": lim.description,
        "is_active": lim.is_active,
        "created_at": lim.created_at.isoformat() if lim.created_at else None,
        "updated_at": lim.updated_at.isoformat() if lim.updated_at else None,
    }


# ============================================================================
# Admin CRUD Endpoints for AI Limits
# ============================================================================

@router.post("/ai-limits")
async def create_ai_limit(
    payload: AILimitCreateIn = Body(...),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Crée une nouvelle limite AI.
    Admin only (protégé par le router parent).
    """
    _validate_limit_input(
        payload.scope,
        payload.limit_type,
        payload.period,
        payload.action_on_limit,
    )

    # Vérifier cohérence scope/ids
    if payload.scope == "user" and not payload.user_id:
        raise HTTPException(400, "user_id is required for scope 'user'")
    if payload.scope == "tenant" and not payload.tenant_id:
        raise HTTPException(400, "tenant_id is required for scope 'tenant'")

    new_limit = AIUsageLimit(
        scope=payload.scope,
        tenant_id=payload.tenant_id,
        user_id=payload.user_id,
        feature_key=payload.feature_key,
        limit_type=payload.limit_type,
        period=payload.period,
        limit_value=Decimal(str(payload.limit_value)),
        alert_threshold_pct=payload.alert_threshold_pct,
        action_on_limit=payload.action_on_limit,
        description=payload.description,
        is_active=payload.is_active,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(new_limit)
    await session.commit()
    await session.refresh(new_limit)

    return {"ok": True, "limit": _limit_to_dict(new_limit)}


@router.get("/ai-limits/{limit_id}")
async def get_ai_limit(
    limit_id: str,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Récupère une limite AI par son ID.
    Admin only.
    """
    lim = await session.get(AIUsageLimit, limit_id)
    if not lim:
        raise HTTPException(404, "Limit not found")
    return {"limit": _limit_to_dict(lim)}


@router.patch("/ai-limits/{limit_id}")
async def update_ai_limit(
    limit_id: str,
    payload: AILimitUpdateIn = Body(...),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Met à jour une limite AI existante.
    Admin only.
    """
    lim = await session.get(AIUsageLimit, limit_id)
    if not lim:
        raise HTTPException(404, "Limit not found")

    # Valider action si fournie
    if payload.action_on_limit is not None:
        if payload.action_on_limit not in VALID_ACTIONS:
            raise HTTPException(400, f"Invalid action_on_limit. Must be one of: {VALID_ACTIONS}")
        lim.action_on_limit = payload.action_on_limit

    if payload.limit_value is not None:
        lim.limit_value = Decimal(str(payload.limit_value))
    if payload.alert_threshold_pct is not None:
        lim.alert_threshold_pct = payload.alert_threshold_pct
    if payload.description is not None:
        lim.description = payload.description
    if payload.is_active is not None:
        lim.is_active = payload.is_active

    lim.updated_at = utcnow()
    await session.commit()
    await session.refresh(lim)

    return {"ok": True, "limit": _limit_to_dict(lim)}


@router.delete("/ai-limits/{limit_id}")
async def delete_ai_limit(
    limit_id: str,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Supprime une limite AI.
    Admin only.
    """
    lim = await session.get(AIUsageLimit, limit_id)
    if not lim:
        raise HTTPException(404, "Limit not found")

    await session.delete(lim)
    await session.commit()

    return {"ok": True, "deleted_id": limit_id}


@router.get("/ai-limits")
async def list_ai_limits(
    scope: Optional[str] = None,
    user_id: Optional[str] = None,
    feature_key: Optional[str] = None,
    is_active: Optional[bool] = None,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Liste toutes les limites AI avec filtres optionnels.
    Admin only.
    """
    query = select(AIUsageLimit).order_by(AIUsageLimit.created_at.desc())

    conditions = []
    if scope:
        conditions.append(AIUsageLimit.scope == scope)
    if user_id:
        conditions.append(AIUsageLimit.user_id == user_id)
    if feature_key:
        conditions.append(AIUsageLimit.feature_key == feature_key)
    if is_active is not None:
        conditions.append(AIUsageLimit.is_active == is_active)

    if conditions:
        query = query.where(*conditions)

    result = (await session.execute(query.limit(100))).scalars().all()

    return {
        "limits": [_limit_to_dict(lim) for lim in result],
        "total": len(result),
    }


@router.post("/ai-limits/set-user-limit")
async def set_user_limit(
    user_id: str = Body(..., embed=True),
    feature_key: Optional[str] = Body(None, embed=True),
    limit_type: str = Body("requests", embed=True),
    period: str = Body("day", embed=True),
    limit_value: float = Body(..., embed=True),
    description: Optional[str] = Body(None, embed=True),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Raccourci pour créer/mettre à jour une limite pour un utilisateur spécifique.
    Si une limite similaire existe déjà, elle est mise à jour.
    Admin only.
    """
    if limit_type not in VALID_LIMIT_TYPES:
        raise HTTPException(400, f"Invalid limit_type. Must be one of: {VALID_LIMIT_TYPES}")
    if period not in VALID_PERIODS:
        raise HTTPException(400, f"Invalid period. Must be one of: {VALID_PERIODS}")

    # Vérifier si l'utilisateur existe
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")

    # Chercher une limite existante avec les mêmes critères
    existing_query = select(AIUsageLimit).where(
        AIUsageLimit.scope == "user",
        AIUsageLimit.user_id == user_id,
        AIUsageLimit.limit_type == limit_type,
        AIUsageLimit.period == period,
    )
    if feature_key:
        existing_query = existing_query.where(AIUsageLimit.feature_key == feature_key)
    else:
        existing_query = existing_query.where(AIUsageLimit.feature_key.is_(None))

    existing = (await session.execute(existing_query)).scalars().first()

    if existing:
        # Mise à jour
        existing.limit_value = Decimal(str(limit_value))
        if description is not None:
            existing.description = description
        existing.is_active = True
        existing.updated_at = utcnow()
        await session.commit()
        await session.refresh(existing)
        return {"ok": True, "action": "updated", "limit": _limit_to_dict(existing)}
    else:
        # Création
        new_limit = AIUsageLimit(
            scope="user",
            user_id=user_id,
            feature_key=feature_key,
            limit_type=limit_type,
            period=period,
            limit_value=Decimal(str(limit_value)),
            alert_threshold_pct=80,
            action_on_limit="block",
            description=description or f"Custom limit for user {user.email or user_id}",
            is_active=True,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        session.add(new_limit)
        await session.commit()
        await session.refresh(new_limit)
        return {"ok": True, "action": "created", "limit": _limit_to_dict(new_limit)}


@router.get("/rate-limits")
async def rate_limits_overview(
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Vue d'ensemble des rate limits et quotas.
    Retourne:
    - Stats globales sur les quotas API keys
    - Top utilisateurs par consommation de quota
    - Limites AI actives
    - Alertes récentes
    """
    start_month, end_month = month_window()
    d7, _ = since(7)
    d30, _ = since(30)

    # ===== API Key Quotas =====

    # Nombre total de clés API actives
    total_active_keys = await session.scalar(
        select(func.count(ApiKey.id)).where(ApiKey.active == True)  # noqa: E712
    )

    # Clés avec usage ce mois
    keys_with_usage = await session.scalar(
        select(func.count(func.distinct(UsageLedger.api_key_id))).where(
            UsageLedger.at >= start_month,
            UsageLedger.at < end_month,
        )
    )

    # Usage total en secondes ce mois
    total_seconds_this_month = await session.scalar(
        select(func.coalesce(func.sum(UsageLedger.seconds), 0)).where(
            UsageLedger.at >= start_month,
            UsageLedger.at < end_month,
        )
    )

    # Top 20 API keys par usage ce mois (avec info user)
    top_keys_query = (
        select(
            ApiKey.id,
            ApiKey.name,
            ApiKey.prefix,
            ApiKey.monthly_seconds,
            ApiKey.user_id,
            User.email,
            User.username,
            func.coalesce(func.sum(UsageLedger.seconds), 0).label("used_seconds"),
        )
        .outerjoin(UsageLedger, (UsageLedger.api_key_id == ApiKey.id) & (UsageLedger.at >= start_month) & (UsageLedger.at < end_month))
        .outerjoin(User, User.id == ApiKey.user_id)
        .where(ApiKey.active == True)  # noqa: E712
        .group_by(ApiKey.id, User.id)
        .order_by(desc("used_seconds"))
        .limit(20)
    )
    top_keys_result = (await session.execute(top_keys_query)).all()

    top_keys = []
    for row in top_keys_result:
        used = int(row.used_seconds or 0)
        allowed = int(row.monthly_seconds or 0)
        pct = round((used / allowed) * 100, 1) if allowed > 0 else 0
        top_keys.append({
            "api_key_id": row.id,
            "api_key_name": row.name,
            "api_key_prefix": row.prefix,
            "user_id": row.user_id,
            "user_email": row.email,
            "username": row.username,
            "used_seconds": used,
            "allowed_seconds": allowed,
            "usage_pct": pct,
            "near_limit": pct >= 80,
            "over_limit": pct >= 100,
        })

    # Clés proches de la limite (>80% usage)
    near_limit_count = sum(1 for k in top_keys if k["near_limit"])
    over_limit_count = sum(1 for k in top_keys if k["over_limit"])

    # ===== AI Usage Limits =====

    # Limites actives
    active_limits = await session.scalar(
        select(func.count(AIUsageLimit.id)).where(AIUsageLimit.is_active == True)  # noqa: E712
    )

    # Limites par scope
    limits_by_scope = (
        await session.execute(
            select(AIUsageLimit.scope, func.count(AIUsageLimit.id))
            .where(AIUsageLimit.is_active == True)  # noqa: E712
            .group_by(AIUsageLimit.scope)
        )
    ).all()

    # Top limites avec leur config
    top_limits_query = (
        select(AIUsageLimit)
        .where(AIUsageLimit.is_active == True)  # noqa: E712
        .order_by(AIUsageLimit.created_at.desc())
        .limit(20)
    )
    top_limits_result = (await session.execute(top_limits_query)).scalars().all()

    limits_list = []
    for lim in top_limits_result:
        limits_list.append({
            "id": lim.id,
            "scope": lim.scope,
            "feature_key": lim.feature_key,
            "limit_type": lim.limit_type,
            "period": lim.period,
            "limit_value": float(lim.limit_value),
            "action_on_limit": lim.action_on_limit,
            "alert_threshold_pct": lim.alert_threshold_pct,
            "description": lim.description,
            "user_id": lim.user_id,
            "tenant_id": lim.tenant_id,
        })

    # ===== AI Usage Alerts =====

    # Alertes actives
    active_alerts_count = await session.scalar(
        select(func.count(AIUsageAlert.id)).where(AIUsageAlert.status == "active")
    )

    # Alertes par sévérité
    alerts_by_severity = (
        await session.execute(
            select(AIUsageAlert.severity, func.count(AIUsageAlert.id))
            .where(AIUsageAlert.status == "active")
            .group_by(AIUsageAlert.severity)
        )
    ).all()

    # 20 dernières alertes
    recent_alerts_query = (
        select(AIUsageAlert)
        .order_by(AIUsageAlert.created_at.desc())
        .limit(20)
    )
    recent_alerts_result = (await session.execute(recent_alerts_query)).scalars().all()

    alerts_list = []
    for alert in recent_alerts_result:
        alerts_list.append({
            "id": alert.id,
            "alert_type": alert.alert_type,
            "severity": alert.severity,
            "status": alert.status,
            "message": alert.message,
            "current_value": float(alert.current_value),
            "threshold_pct_reached": alert.threshold_pct_reached,
            "feature_key": alert.feature_key,
            "user_id": alert.user_id,
            "created_at": alert.created_at.isoformat() if alert.created_at else None,
        })

    # ===== AI Usage Stats =====

    # Usage AI total 24h, 7j, 30j
    d1, _ = since(1)

    ai_usage_24h = await session.scalar(
        select(func.count(AIUsageLog.id)).where(AIUsageLog.created_at >= d1)
    )
    ai_usage_7d = await session.scalar(
        select(func.count(AIUsageLog.id)).where(AIUsageLog.created_at >= d7)
    )
    ai_usage_30d = await session.scalar(
        select(func.count(AIUsageLog.id)).where(AIUsageLog.created_at >= d30)
    )

    # Coût AI total
    ai_cost_24h = await session.scalar(
        select(func.coalesce(func.sum(AIUsageLog.cost_usd), 0)).where(AIUsageLog.created_at >= d1)
    )
    ai_cost_7d = await session.scalar(
        select(func.coalesce(func.sum(AIUsageLog.cost_usd), 0)).where(AIUsageLog.created_at >= d7)
    )
    ai_cost_30d = await session.scalar(
        select(func.coalesce(func.sum(AIUsageLog.cost_usd), 0)).where(AIUsageLog.created_at >= d30)
    )

    # Rate limited requests
    rate_limited_24h = await session.scalar(
        select(func.count(AIUsageLog.id)).where(
            AIUsageLog.created_at >= d1,
            AIUsageLog.status == "rate_limited"
        )
    )
    rate_limited_7d = await session.scalar(
        select(func.count(AIUsageLog.id)).where(
            AIUsageLog.created_at >= d7,
            AIUsageLog.status == "rate_limited"
        )
    )
    rate_limited_30d = await session.scalar(
        select(func.count(AIUsageLog.id)).where(
            AIUsageLog.created_at >= d30,
            AIUsageLog.status == "rate_limited"
        )
    )

    # Top users par usage AI (30j)
    top_ai_users_query = (
        select(
            AIUsageLog.user_id,
            User.email,
            User.username,
            func.count(AIUsageLog.id).label("requests"),
            func.coalesce(func.sum(AIUsageLog.tokens_total), 0).label("tokens"),
            func.coalesce(func.sum(AIUsageLog.cost_usd), 0).label("cost"),
        )
        .outerjoin(User, User.id == AIUsageLog.user_id)
        .where(AIUsageLog.created_at >= d30, AIUsageLog.user_id.is_not(None))
        .group_by(AIUsageLog.user_id, User.id)
        .order_by(desc("requests"))
        .limit(15)
    )
    top_ai_users_result = (await session.execute(top_ai_users_query)).all()

    top_ai_users = []
    for row in top_ai_users_result:
        top_ai_users.append({
            "user_id": row.user_id,
            "email": row.email,
            "username": row.username,
            "requests": int(row.requests or 0),
            "tokens": int(row.tokens or 0),
            "cost_usd": round(float(row.cost or 0), 4),
        })

    # Usage par feature (30j)
    usage_by_feature_query = (
        select(
            AIUsageLog.feature_key,
            func.count(AIUsageLog.id).label("requests"),
            func.coalesce(func.sum(AIUsageLog.cost_usd), 0).label("cost"),
        )
        .where(AIUsageLog.created_at >= d30)
        .group_by(AIUsageLog.feature_key)
        .order_by(desc("requests"))
        .limit(10)
    )
    usage_by_feature_result = (await session.execute(usage_by_feature_query)).all()

    usage_by_feature = []
    for row in usage_by_feature_result:
        usage_by_feature.append({
            "feature_key": row.feature_key,
            "requests": int(row.requests or 0),
            "cost_usd": round(float(row.cost or 0), 4),
        })

    return {
        "api_keys": {
            "total_active": int(total_active_keys or 0),
            "with_usage_this_month": int(keys_with_usage or 0),
            "total_seconds_this_month": int(total_seconds_this_month or 0),
            "near_limit_count": near_limit_count,
            "over_limit_count": over_limit_count,
            "top_by_usage": top_keys,
        },
        "ai_limits": {
            "active_count": int(active_limits or 0),
            "by_scope": {s: c for s, c in limits_by_scope},
            "limits": limits_list,
        },
        "ai_alerts": {
            "active_count": int(active_alerts_count or 0),
            "by_severity": {s: c for s, c in alerts_by_severity},
            "recent": alerts_list,
        },
        "ai_usage": {
            "requests": {
                "24h": int(ai_usage_24h or 0),
                "7d": int(ai_usage_7d or 0),
                "30d": int(ai_usage_30d or 0),
            },
            "cost_usd": {
                "24h": round(float(ai_cost_24h or 0), 4),
                "7d": round(float(ai_cost_7d or 0), 4),
                "30d": round(float(ai_cost_30d or 0), 4),
            },
            "rate_limited": {
                "24h": int(rate_limited_24h or 0),
                "7d": int(rate_limited_7d or 0),
                "30d": int(rate_limited_30d or 0),
            },
            "top_users": top_ai_users,
            "by_feature": usage_by_feature,
        },
    }
