# services/ai_usage.py
"""
Service de tracking et rate limiting pour les appels IA.
Permet de:
- Logger chaque appel IA avec ses métriques
- Vérifier les limites avant un appel
- Bloquer les abus automatiquement
- Générer des alertes
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional, Literal, Any
from dataclasses import dataclass

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    AIUsageLog, AIUsageLimit, AIUsageAlert,
    utcnow, UTC
)


# ============================================================================
# PRICING DES MODÈLES IA (coût par 1M tokens)
# ============================================================================

AI_MODEL_PRICING: dict[str, dict[str, float]] = {
    # OpenAI
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-4": {"input": 30.00, "output": 60.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
    "o1": {"input": 15.00, "output": 60.00},
    "o1-mini": {"input": 3.00, "output": 12.00},
    # Anthropic
    "claude-3-5-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-opus": {"input": 15.00, "output": 75.00},
    "claude-3-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-haiku": {"input": 0.25, "output": 1.25},
    # Mistral
    "mistral-large": {"input": 2.00, "output": 6.00},
    "mistral-medium": {"input": 2.70, "output": 8.10},
    "mistral-small": {"input": 0.20, "output": 0.60},
    "codestral": {"input": 0.20, "output": 0.60},
    # Default fallback
    "_default": {"input": 1.00, "output": 3.00},
}


def estimate_cost_usd(
    model: str,
    tokens_input: int,
    tokens_output: int
) -> Decimal:
    """Estime le coût d'un appel IA en USD."""
    # Normaliser le nom du modèle (enlever les suffixes de date, etc.)
    model_key = model.lower()
    for key in AI_MODEL_PRICING:
        if key in model_key:
            pricing = AI_MODEL_PRICING[key]
            break
    else:
        pricing = AI_MODEL_PRICING["_default"]

    cost_input = (tokens_input / 1_000_000) * pricing["input"]
    cost_output = (tokens_output / 1_000_000) * pricing["output"]
    return Decimal(str(round(cost_input + cost_output, 8)))


# ============================================================================
# PÉRIODE → TIMEDELTA
# ============================================================================

PERIOD_TO_DELTA: dict[str, timedelta | None] = {
    "minute": timedelta(minutes=1),
    "hour": timedelta(hours=1),
    "day": timedelta(days=1),
    "week": timedelta(weeks=1),
    "month": timedelta(days=30),
    "lifetime": None,  # Pas de fenêtre temporelle
}


# ============================================================================
# DATA CLASSES POUR LES RÉSULTATS
# ============================================================================

@dataclass
class LimitCheckResult:
    """Résultat de la vérification des limites."""
    allowed: bool
    limit_id: Optional[str] = None
    limit_type: Optional[str] = None
    current_value: Decimal = Decimal("0")
    limit_value: Decimal = Decimal("0")
    usage_pct: int = 0
    action: str = "allow"  # "allow", "block", "warn", "log"
    message: Optional[str] = None


@dataclass
class UsageStats:
    """Statistiques d'utilisation."""
    total_requests: int = 0
    total_tokens: int = 0
    total_cost_usd: Decimal = Decimal("0")
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None


# ============================================================================
# FONCTIONS PRINCIPALES
# ============================================================================

async def log_ai_usage(
    session: AsyncSession,
    *,
    tenant_id: str,
    feature_key: str,
    provider: str,
    model: str,
    tokens_input: int = 0,
    tokens_output: int = 0,
    user_id: Optional[str] = None,
    function_id: Optional[str] = None,
    run_id: Optional[str] = None,
    latency_ms: Optional[int] = None,
    status: str = "success",
    error_message: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> AIUsageLog:
    """
    Enregistre un appel IA dans le log.

    Args:
        session: Session SQLAlchemy
        tenant_id: ID du tenant
        feature_key: Clé de la feature (ex: "publish_pricing", "code_generation")
        provider: Provider IA (ex: "openai", "anthropic")
        model: Modèle utilisé (ex: "gpt-4o-mini")
        tokens_input: Nombre de tokens en entrée
        tokens_output: Nombre de tokens en sortie
        user_id: ID de l'utilisateur (optionnel)
        function_id: ID de la fonction concernée (optionnel)
        run_id: ID du run concerné (optionnel)
        latency_ms: Durée de l'appel en ms (optionnel)
        status: Statut de l'appel ("success", "error", "rate_limited", "timeout")
        error_message: Message d'erreur si applicable
        metadata: Métadonnées additionnelles

    Returns:
        L'entrée de log créée
    """
    tokens_total = tokens_input + tokens_output
    cost_usd = estimate_cost_usd(model, tokens_input, tokens_output)

    log_entry = AIUsageLog(
        tenant_id=tenant_id,
        user_id=user_id,
        function_id=function_id,
        run_id=run_id,
        feature_key=feature_key,
        provider=provider,
        model=model,
        tokens_input=tokens_input,
        tokens_output=tokens_output,
        tokens_total=tokens_total,
        cost_usd=cost_usd,
        latency_ms=latency_ms,
        status=status,
        error_message=error_message,
        metadata_json=metadata or {},
    )

    session.add(log_entry)
    await session.flush()

    return log_entry


async def get_usage_stats(
    session: AsyncSession,
    *,
    period: str,
    tenant_id: Optional[str] = None,
    user_id: Optional[str] = None,
    feature_key: Optional[str] = None,
) -> UsageStats:
    """
    Récupère les statistiques d'utilisation pour une période donnée.

    Args:
        session: Session SQLAlchemy
        period: Période ("minute", "hour", "day", "week", "month", "lifetime")
        tenant_id: Filtrer par tenant
        user_id: Filtrer par utilisateur
        feature_key: Filtrer par feature

    Returns:
        Statistiques agrégées
    """
    now = utcnow()
    delta = PERIOD_TO_DELTA.get(period)

    if delta:
        period_start = now - delta
    else:
        period_start = None

    # Construire la requête
    conditions = []
    if period_start:
        conditions.append(AIUsageLog.created_at >= period_start)
    if tenant_id:
        conditions.append(AIUsageLog.tenant_id == tenant_id)
    if user_id:
        conditions.append(AIUsageLog.user_id == user_id)
    if feature_key:
        conditions.append(AIUsageLog.feature_key == feature_key)

    # Requête d'agrégation
    query = select(
        func.count(AIUsageLog.id).label("total_requests"),
        func.coalesce(func.sum(AIUsageLog.tokens_total), 0).label("total_tokens"),
        func.coalesce(func.sum(AIUsageLog.cost_usd), 0).label("total_cost_usd"),
    )

    if conditions:
        query = query.where(and_(*conditions))

    result = await session.execute(query)
    row = result.one()

    return UsageStats(
        total_requests=row.total_requests or 0,
        total_tokens=row.total_tokens or 0,
        total_cost_usd=Decimal(str(row.total_cost_usd or 0)),
        period_start=period_start,
        period_end=now,
    )


async def check_limits(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: Optional[str] = None,
    feature_key: str,
) -> LimitCheckResult:
    """
    Vérifie si les limites d'utilisation IA sont respectées.

    Vérifie dans l'ordre:
    1. Limites globales
    2. Limites par tenant
    3. Limites par utilisateur
    4. Limites par feature

    Args:
        session: Session SQLAlchemy
        tenant_id: ID du tenant
        user_id: ID de l'utilisateur (optionnel)
        feature_key: Clé de la feature

    Returns:
        Résultat de la vérification avec action recommandée
    """
    # Récupérer toutes les limites actives applicables
    # NOTE: Pour scope="user", on accepte:
    #   - user_id == current_user (limite spécifique à cet utilisateur)
    #   - user_id IS NULL (limite par défaut qui s'applique à tous les utilisateurs)
    # NOTE: Une limite user peut aussi avoir un feature_key pour limiter une feature spécifique
    conditions = [
        AIUsageLimit.is_active == True,
        or_(
            AIUsageLimit.scope == "global",
            and_(AIUsageLimit.scope == "tenant", AIUsageLimit.tenant_id == tenant_id),
            # Limites user: soit pour cet user spécifiquement, soit par défaut (user_id IS NULL)
            # + optionnellement filtrée par feature_key
            and_(
                AIUsageLimit.scope == "user",
                or_(
                    AIUsageLimit.user_id == user_id,
                    AIUsageLimit.user_id.is_(None)
                ),
                # Feature key: soit null (toutes features), soit match exacte
                or_(
                    AIUsageLimit.feature_key.is_(None),
                    AIUsageLimit.feature_key == feature_key
                )
            ) if user_id else False,
            and_(AIUsageLimit.scope == "feature", AIUsageLimit.feature_key == feature_key),
        )
    ]

    query = select(AIUsageLimit).where(and_(*conditions))
    result = await session.execute(query)
    limits = result.scalars().all()

    if not limits:
        return LimitCheckResult(allowed=True, action="allow")

    # Vérifier chaque limite
    for limit in limits:
        # Calculer l'utilisation actuelle
        # Pour les limites "user" (même avec user_id=null), on vérifie l'usage du user courant
        stats = await get_usage_stats(
            session,
            period=limit.period,
            tenant_id=tenant_id if limit.scope in ("tenant", "user", "feature") else None,
            user_id=user_id if limit.scope == "user" else None,
            feature_key=feature_key if limit.scope == "feature" or (limit.scope == "user" and limit.feature_key) else None,
        )

        # Déterminer la valeur actuelle selon le type de limite
        if limit.limit_type == "requests":
            current_value = Decimal(stats.total_requests)
        elif limit.limit_type == "tokens":
            current_value = Decimal(stats.total_tokens)
        elif limit.limit_type == "cost_usd":
            current_value = stats.total_cost_usd
        else:
            continue

        # Calculer le pourcentage d'utilisation
        if limit.limit_value > 0:
            usage_pct = int((current_value / limit.limit_value) * 100)
        else:
            usage_pct = 0

        # Vérifier si la limite est dépassée
        if current_value >= limit.limit_value:
            return LimitCheckResult(
                allowed=limit.action_on_limit != "block",
                limit_id=limit.id,
                limit_type=limit.limit_type,
                current_value=current_value,
                limit_value=limit.limit_value,
                usage_pct=min(usage_pct, 100),
                action=limit.action_on_limit,
                message=f"Limite {limit.limit_type} atteinte: {current_value}/{limit.limit_value} ({limit.period})"
            )

        # Vérifier si on approche du seuil d'alerte
        if usage_pct >= limit.alert_threshold_pct:
            # Créer une alerte si on n'en a pas déjà une active
            await _maybe_create_alert(
                session,
                limit=limit,
                current_value=current_value,
                usage_pct=usage_pct,
                tenant_id=tenant_id,
                user_id=user_id,
                feature_key=feature_key,
            )

    return LimitCheckResult(allowed=True, action="allow")


async def _maybe_create_alert(
    session: AsyncSession,
    *,
    limit: AIUsageLimit,
    current_value: Decimal,
    usage_pct: int,
    tenant_id: str,
    user_id: Optional[str],
    feature_key: str,
) -> Optional[AIUsageAlert]:
    """Crée une alerte si aucune alerte active n'existe pour cette limite."""
    # Vérifier s'il y a déjà une alerte active
    existing = await session.execute(
        select(AIUsageAlert).where(
            and_(
                AIUsageAlert.limit_id == limit.id,
                AIUsageAlert.status == "active",
            )
        )
    )
    if existing.scalars().first():
        return None

    # Déterminer la sévérité
    if usage_pct >= 100:
        severity = "critical"
        alert_type = "limit_exceeded"
    elif usage_pct >= 90:
        severity = "warning"
        alert_type = "threshold_reached"
    else:
        severity = "info"
        alert_type = "threshold_reached"

    alert = AIUsageAlert(
        limit_id=limit.id,
        tenant_id=tenant_id,
        user_id=user_id,
        feature_key=feature_key,
        alert_type=alert_type,
        severity=severity,
        current_value=current_value,
        threshold_pct_reached=usage_pct,
        message=f"Utilisation IA à {usage_pct}% de la limite ({limit.limit_type}: {current_value}/{limit.limit_value})",
    )

    session.add(alert)
    await session.flush()

    return alert


async def create_limit(
    session: AsyncSession,
    *,
    scope: Literal["global", "tenant", "user", "feature"],
    limit_type: Literal["requests", "tokens", "cost_usd"],
    period: Literal["minute", "hour", "day", "week", "month", "lifetime"],
    limit_value: Decimal | float | int,
    tenant_id: Optional[str] = None,
    user_id: Optional[str] = None,
    feature_key: Optional[str] = None,
    alert_threshold_pct: int = 80,
    action_on_limit: Literal["block", "warn", "log"] = "block",
    description: Optional[str] = None,
) -> AIUsageLimit:
    """
    Crée une nouvelle limite d'utilisation IA.

    Args:
        scope: Portée de la limite
        limit_type: Type de limite (requests, tokens, cost_usd)
        period: Période de la limite
        limit_value: Valeur de la limite
        tenant_id: ID du tenant (si scope=tenant/user/feature)
        user_id: ID de l'utilisateur (si scope=user)
        feature_key: Clé de la feature (si scope=feature)
        alert_threshold_pct: % à partir duquel alerter (défaut: 80)
        action_on_limit: Action quand limite atteinte (défaut: block)
        description: Description de la limite

    Returns:
        La limite créée
    """
    limit = AIUsageLimit(
        scope=scope,
        tenant_id=tenant_id,
        user_id=user_id,
        feature_key=feature_key,
        limit_type=limit_type,
        period=period,
        limit_value=Decimal(str(limit_value)),
        alert_threshold_pct=alert_threshold_pct,
        action_on_limit=action_on_limit,
        description=description,
    )

    session.add(limit)
    await session.flush()

    return limit


async def get_active_alerts(
    session: AsyncSession,
    *,
    tenant_id: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 50,
) -> list[AIUsageAlert]:
    """Récupère les alertes actives."""
    conditions = [AIUsageAlert.status == "active"]

    if tenant_id:
        conditions.append(AIUsageAlert.tenant_id == tenant_id)
    if severity:
        conditions.append(AIUsageAlert.severity == severity)

    query = (
        select(AIUsageAlert)
        .where(and_(*conditions))
        .order_by(AIUsageAlert.created_at.desc())
        .limit(limit)
    )

    result = await session.execute(query)
    return list(result.scalars().all())


async def acknowledge_alert(
    session: AsyncSession,
    alert_id: str,
    acknowledged_by: str,
) -> Optional[AIUsageAlert]:
    """Marque une alerte comme reconnue."""
    result = await session.execute(
        select(AIUsageAlert).where(AIUsageAlert.id == alert_id)
    )
    alert = result.scalars().first()

    if not alert:
        return None

    alert.status = "acknowledged"
    alert.acknowledged_by = acknowledged_by
    alert.acknowledged_at = utcnow()

    await session.flush()
    return alert


async def resolve_alert(
    session: AsyncSession,
    alert_id: str,
) -> Optional[AIUsageAlert]:
    """Marque une alerte comme résolue."""
    result = await session.execute(
        select(AIUsageAlert).where(AIUsageAlert.id == alert_id)
    )
    alert = result.scalars().first()

    if not alert:
        return None

    alert.status = "resolved"
    alert.resolved_at = utcnow()

    await session.flush()
    return alert


# ============================================================================
# DÉCORATEUR POUR WRAPPER LES APPELS IA
# ============================================================================

class AIUsageTracker:
    """
    Context manager pour tracker un appel IA.

    Usage:
        async with AIUsageTracker(session, tenant_id="...", feature_key="publish_pricing") as tracker:
            # Vérifier les limites
            if not tracker.check_result.allowed:
                raise HTTPException(429, "Limite IA atteinte")

            # Faire l'appel IA
            response = await openai_call(...)

            # Logger l'utilisation
            tracker.set_usage(
                provider="openai",
                model="gpt-4o-mini",
                tokens_input=response.usage.prompt_tokens,
                tokens_output=response.usage.completion_tokens,
            )
    """

    def __init__(
        self,
        session: AsyncSession,
        tenant_id: str,
        feature_key: str,
        user_id: Optional[str] = None,
        function_id: Optional[str] = None,
        run_id: Optional[str] = None,
    ):
        self.session = session
        self.tenant_id = tenant_id
        self.feature_key = feature_key
        self.user_id = user_id
        self.function_id = function_id
        self.run_id = run_id

        self.check_result: Optional[LimitCheckResult] = None
        self._start_time: Optional[float] = None

        # Données à logger
        self._provider: Optional[str] = None
        self._model: Optional[str] = None
        self._tokens_input: int = 0
        self._tokens_output: int = 0
        self._status: str = "success"
        self._error_message: Optional[str] = None
        self._metadata: dict = {}

    async def __aenter__(self) -> "AIUsageTracker":
        # Vérifier les limites
        self.check_result = await check_limits(
            self.session,
            tenant_id=self.tenant_id,
            user_id=self.user_id,
            feature_key=self.feature_key,
        )
        self._start_time = time.time()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # Calculer la latence
        latency_ms = None
        if self._start_time:
            latency_ms = int((time.time() - self._start_time) * 1000)

        # Déterminer le statut si erreur
        if exc_type:
            self._status = "error"
            self._error_message = str(exc_val)[:500] if exc_val else None

        # Logger l'utilisation si on a les infos du provider/model
        if self._provider and self._model:
            await log_ai_usage(
                self.session,
                tenant_id=self.tenant_id,
                user_id=self.user_id,
                function_id=self.function_id,
                run_id=self.run_id,
                feature_key=self.feature_key,
                provider=self._provider,
                model=self._model,
                tokens_input=self._tokens_input,
                tokens_output=self._tokens_output,
                latency_ms=latency_ms,
                status=self._status,
                error_message=self._error_message,
                metadata=self._metadata,
            )

        # Ne pas supprimer l'exception
        return False

    def set_usage(
        self,
        provider: str,
        model: str,
        tokens_input: int = 0,
        tokens_output: int = 0,
        metadata: Optional[dict] = None,
    ):
        """Définit les métriques d'utilisation après l'appel IA."""
        self._provider = provider
        self._model = model
        self._tokens_input = tokens_input
        self._tokens_output = tokens_output
        if metadata:
            self._metadata.update(metadata)

    def set_error(self, status: str, message: Optional[str] = None):
        """Définit une erreur manuellement."""
        self._status = status
        self._error_message = message[:500] if message else None


# ============================================================================
# FONCTIONS UTILITAIRES POUR SETUP INITIAL
# ============================================================================

async def setup_default_limits(session: AsyncSession) -> list[AIUsageLimit]:
    """
    Configure les limites par défaut pour le système.
    À appeler une fois au démarrage ou via un script admin.
    """
    default_limits = [
        # Limite globale: 1000 USD / jour
        {
            "scope": "global",
            "limit_type": "cost_usd",
            "period": "day",
            "limit_value": 1000,
            "alert_threshold_pct": 70,
            "description": "Limite globale quotidienne de coût IA",
        },
        # Limite par utilisateur: 100 requêtes / heure
        {
            "scope": "user",
            "limit_type": "requests",
            "period": "hour",
            "limit_value": 100,
            "description": "Limite de requêtes par utilisateur par heure",
        },
        # Limite par utilisateur: 10 USD / jour
        {
            "scope": "user",
            "limit_type": "cost_usd",
            "period": "day",
            "limit_value": 10,
            "description": "Limite de coût par utilisateur par jour",
        },
        # ⚠️ LIMITE CRITIQUE: 5 requêtes par jour par utilisateur pour publish_pricing
        {
            "scope": "user",
            "limit_type": "requests",
            "period": "day",
            "limit_value": 5,
            "feature_key": "publish_pricing",
            "alert_threshold_pct": 60,
            "description": "Limite de génération de pricing IA par utilisateur (5/jour)",
        },
        # Limite feature publish_pricing: 50 requêtes / minute (anti-spam global)
        {
            "scope": "feature",
            "limit_type": "requests",
            "period": "minute",
            "limit_value": 50,
            "feature_key": "publish_pricing",
            "description": "Anti-spam global pour la génération de pricing",
        },
    ]

    created = []
    for limit_data in default_limits:
        limit = await create_limit(session, **limit_data)
        created.append(limit)

    return created
