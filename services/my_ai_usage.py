# services/my_ai_usage.py
"""
API endpoint pour que les utilisateurs consultent leur propre usage AI.
Accessible uniquement en mode developpeur ou beta tester.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, User, dep_jwt_user, utcnow, UTC
from core.models.ai_usage import AIUsageLog, AIUsageLimit, AIUsageAlert

router = APIRouter(prefix="/me/ai-usage", tags=["ai-usage"])


# ============================================================================
# HELPERS
# ============================================================================

PERIOD_TO_DELTA: dict[str, timedelta | None] = {
    "minute": timedelta(minutes=1),
    "hour": timedelta(hours=1),
    "day": timedelta(days=1),
    "week": timedelta(weeks=1),
    "month": timedelta(days=30),
    "lifetime": None,
}


async def _get_user_settings(session: AsyncSession, user_id: str) -> dict:
    """Récupère les settings utilisateur depuis UserProfile."""
    from core import UserProfile
    prof = await session.get(UserProfile, user_id)
    if not prof:
        return {}
    prefs = prof.prefs_json or {}
    return prefs.get("settings", {})


def _check_developer_or_beta(settings: dict) -> bool:
    """Vérifie si l'utilisateur est développeur ou beta testeur."""
    return bool(settings.get("ui.is_developer")) or bool(settings.get("ui.is_beta_tester"))


# ============================================================================
# ENDPOINT: Vue d'ensemble de l'usage AI de l'utilisateur
# ============================================================================

@router.get("")
async def get_my_ai_usage(
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """
    Retourne les statistiques d'usage AI de l'utilisateur connecté.
    Accessible uniquement aux développeurs et beta testers.
    Note: Les informations de coût et de modèle ne sont pas exposées.
    """
    # Vérifier accès
    settings = await _get_user_settings(session, current.id)
    if not _check_developer_or_beta(settings):
        raise HTTPException(403, "Cette fonctionnalité nécessite le mode développeur ou beta testeur.")

    now = utcnow()
    d1 = now - timedelta(days=1)
    d7 = now - timedelta(days=7)
    d30 = now - timedelta(days=30)

    # ===== Stats globales utilisateur =====

    # Requests count
    requests_24h = await session.scalar(
        select(func.count(AIUsageLog.id)).where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d1
        )
    ) or 0

    requests_7d = await session.scalar(
        select(func.count(AIUsageLog.id)).where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d7
        )
    ) or 0

    requests_30d = await session.scalar(
        select(func.count(AIUsageLog.id)).where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d30
        )
    ) or 0

    requests_total = await session.scalar(
        select(func.count(AIUsageLog.id)).where(
            AIUsageLog.user_id == current.id
        )
    ) or 0

    # Tokens count
    tokens_24h = await session.scalar(
        select(func.coalesce(func.sum(AIUsageLog.tokens_total), 0)).where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d1
        )
    ) or 0

    tokens_7d = await session.scalar(
        select(func.coalesce(func.sum(AIUsageLog.tokens_total), 0)).where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d7
        )
    ) or 0

    tokens_30d = await session.scalar(
        select(func.coalesce(func.sum(AIUsageLog.tokens_total), 0)).where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d30
        )
    ) or 0

    tokens_total = await session.scalar(
        select(func.coalesce(func.sum(AIUsageLog.tokens_total), 0)).where(
            AIUsageLog.user_id == current.id
        )
    ) or 0

    # ===== Usage par feature (30 derniers jours) =====
    usage_by_feature_query = (
        select(
            AIUsageLog.feature_key,
            func.count(AIUsageLog.id).label("requests"),
            func.coalesce(func.sum(AIUsageLog.tokens_total), 0).label("tokens"),
        )
        .where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d30
        )
        .group_by(AIUsageLog.feature_key)
        .order_by(desc("requests"))
    )
    usage_by_feature_result = (await session.execute(usage_by_feature_query)).all()

    usage_by_feature = []
    for row in usage_by_feature_result:
        usage_by_feature.append({
            "feature_key": row.feature_key,
            "requests": int(row.requests or 0),
            "tokens": int(row.tokens or 0),
        })

    # ===== Limites applicables à l'utilisateur =====
    # Récupère les limites de scope "user" qui s'appliquent à cet utilisateur
    # Note: On filtre pour ne pas exposer les limites de type "cost_usd"
    limits_query = (
        select(AIUsageLimit)
        .where(
            AIUsageLimit.is_active == True,
            AIUsageLimit.scope == "user",
            AIUsageLimit.limit_type != "cost_usd",  # Ne pas exposer les limites de coût
            # Limite par défaut (user_id NULL) ou spécifique à cet utilisateur
            (AIUsageLimit.user_id == current.id) | (AIUsageLimit.user_id.is_(None))
        )
        .order_by(AIUsageLimit.feature_key.nullsfirst(), AIUsageLimit.created_at)
    )
    limits_result = (await session.execute(limits_query)).scalars().all()

    limits_with_usage = []
    for lim in limits_result:
        # Calculer l'usage actuel pour cette limite
        delta = PERIOD_TO_DELTA.get(lim.period)
        period_start = now - delta if delta else None

        conditions = [AIUsageLog.user_id == current.id]
        if period_start:
            conditions.append(AIUsageLog.created_at >= period_start)
        if lim.feature_key:
            conditions.append(AIUsageLog.feature_key == lim.feature_key)

        if lim.limit_type == "requests":
            current_value = await session.scalar(
                select(func.count(AIUsageLog.id)).where(*conditions)
            ) or 0
        elif lim.limit_type == "tokens":
            current_value = await session.scalar(
                select(func.coalesce(func.sum(AIUsageLog.tokens_total), 0)).where(*conditions)
            ) or 0
        else:
            current_value = 0

        limit_value = float(lim.limit_value)
        current_float = float(current_value)
        usage_pct = round((current_float / limit_value) * 100, 1) if limit_value > 0 else 0

        limits_with_usage.append({
            "id": lim.id,
            "feature_key": lim.feature_key,
            "limit_type": lim.limit_type,
            "period": lim.period,
            "limit_value": limit_value,
            "current_value": current_float,
            "usage_pct": min(usage_pct, 100),
            "remaining": max(0, limit_value - current_float),
            "alert_threshold_pct": lim.alert_threshold_pct,
            "action_on_limit": lim.action_on_limit,
            "description": lim.description,
            "near_limit": usage_pct >= lim.alert_threshold_pct,
            "over_limit": usage_pct >= 100,
        })

    # ===== Historique récent (dernières 50 requêtes) =====
    recent_logs_query = (
        select(AIUsageLog)
        .where(AIUsageLog.user_id == current.id)
        .order_by(AIUsageLog.created_at.desc())
        .limit(50)
    )
    recent_logs_result = (await session.execute(recent_logs_query)).scalars().all()

    recent_logs = []
    for log in recent_logs_result:
        recent_logs.append({
            "id": log.id,
            "feature_key": log.feature_key,
            "tokens_input": log.tokens_input,
            "tokens_output": log.tokens_output,
            "tokens_total": log.tokens_total,
            "latency_ms": log.latency_ms,
            "status": log.status,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        })

    # ===== Alertes actives de l'utilisateur =====
    alerts_query = (
        select(AIUsageAlert)
        .where(
            AIUsageAlert.user_id == current.id,
            AIUsageAlert.status == "active"
        )
        .order_by(AIUsageAlert.created_at.desc())
        .limit(10)
    )
    alerts_result = (await session.execute(alerts_query)).scalars().all()

    alerts = []
    for alert in alerts_result:
        alerts.append({
            "id": alert.id,
            "alert_type": alert.alert_type,
            "severity": alert.severity,
            "message": alert.message,
            "feature_key": alert.feature_key,
            "threshold_pct_reached": alert.threshold_pct_reached,
            "created_at": alert.created_at.isoformat() if alert.created_at else None,
        })

    # ===== Usage par jour (30 derniers jours pour le graphique) =====
    daily_usage_query = (
        select(
            func.date(AIUsageLog.created_at).label("date"),
            func.count(AIUsageLog.id).label("requests"),
            func.coalesce(func.sum(AIUsageLog.tokens_total), 0).label("tokens"),
        )
        .where(
            AIUsageLog.user_id == current.id,
            AIUsageLog.created_at >= d30
        )
        .group_by(func.date(AIUsageLog.created_at))
        .order_by(func.date(AIUsageLog.created_at))
    )
    daily_usage_result = (await session.execute(daily_usage_query)).all()

    daily_usage = []
    for row in daily_usage_result:
        daily_usage.append({
            "date": str(row.date) if row.date else None,
            "requests": int(row.requests or 0),
            "tokens": int(row.tokens or 0),
        })

    return {
        "summary": {
            "requests": {
                "24h": int(requests_24h),
                "7d": int(requests_7d),
                "30d": int(requests_30d),
                "total": int(requests_total),
            },
            "tokens": {
                "24h": int(tokens_24h),
                "7d": int(tokens_7d),
                "30d": int(tokens_30d),
                "total": int(tokens_total),
            },
        },
        "limits": limits_with_usage,
        "usage_by_feature": usage_by_feature,
        "daily_usage": daily_usage,
        "recent_logs": recent_logs,
        "alerts": alerts,
    }
