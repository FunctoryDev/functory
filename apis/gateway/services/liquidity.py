# apis/gateway/services/liquidity.py
"""
Service de gestion de la poche de liquidité des fonctions.

La poche de liquidité sert de tampon financier pour absorber les différences
entre le prix fixé par le créateur et le coût réel d'infrastructure.

Flux:
1. Chaque run commercial contribue ou absorbe de la liquidité
2. Si prix > coût: l'excédent est contribué à la poche
3. Si prix < coût: la poche absorbe le déficit
4. Si la poche est suffisamment remplie: la fonction devient "safe"
5. Si le coût dépasse prix + liquidité disponible: le run peut être coupé
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    FunctionLiquidity, FunctionMonetization, ComputeTier, Run, utcnow
)


async def get_or_create_liquidity(
    session: AsyncSession,
    function_id: str,
    *,
    safety_threshold: Optional[Decimal] = None
) -> FunctionLiquidity:
    """
    Récupère ou crée la poche de liquidité pour une fonction.

    Args:
        session: Session de base de données
        function_id: ID de la fonction
        safety_threshold: Seuil de sécurité personnalisé (optionnel)

    Returns:
        FunctionLiquidity: La poche de liquidité
    """
    liquidity = await session.get(FunctionLiquidity, function_id)

    if liquidity is None:
        liquidity = FunctionLiquidity(
            function_id=function_id,
            liquidity_balance=Decimal("0"),
            total_contributed=Decimal("0"),
            total_absorbed=Decimal("0"),
            safety_threshold=safety_threshold or Decimal("1000"),
            is_refund_safe=False,
            runs_contributed_count=0,
            runs_absorbed_count=0,
            runs_cut_count=0,
        )
        session.add(liquidity)
        await session.flush()

    return liquidity


async def calculate_infra_cost(
    session: AsyncSession,
    run: Run,
    compute_tier: Optional[ComputeTier] = None
) -> Decimal:
    """
    Calcule le coût d'infrastructure réel pour un run.

    Le coût est basé sur:
    - Le compute tier utilisé (si disponible)
    - Le nombre de secondes facturées

    Args:
        session: Session de base de données
        run: Le run à calculer
        compute_tier: Le compute tier (optionnel, sera chargé si non fourni)

    Returns:
        Decimal: Le coût en tokens
    """
    if compute_tier is None and run.compute_tier_id:
        compute_tier = await session.get(ComputeTier, run.compute_tier_id)

    if compute_tier is None:
        # Pas de compute tier = pas de coût d'infrastructure trackable
        return Decimal("0")

    billed_seconds = Decimal(run.billed_seconds or 0)

    # Coût fixe + coût par seconde
    fixed_cost = Decimal(compute_tier.price_fixed_tokens or 0)
    per_second_cost = Decimal(compute_tier.price_per_second_tokens or 0)

    total_cost = fixed_cost + (per_second_cost * billed_seconds)

    return total_cost


async def calculate_price_paid(
    session: AsyncSession,
    run: Run,
    monetization: Optional[FunctionMonetization] = None
) -> Decimal:
    """
    Calcule le prix payé par l'utilisateur pour un run.

    Le prix est basé sur:
    - La monetization de la fonction
    - Le nombre de secondes facturées

    Args:
        session: Session de base de données
        run: Le run à calculer
        monetization: La monetization (optionnel, sera chargée si non fournie)

    Returns:
        Decimal: Le prix en tokens
    """
    if monetization is None and run.function_id:
        result = await session.execute(
            select(FunctionMonetization).where(
                FunctionMonetization.function_id == run.function_id
            )
        )
        monetization = result.scalars().first()

    if monetization is None:
        return Decimal("0")

    billed_seconds = Decimal(run.billed_seconds or 0)

    # Prix fixe + prix par seconde
    fixed_price = Decimal(monetization.price_fixed_tokens or 0)
    per_second_price = Decimal(monetization.price_per_second_tokens or 0)

    total_price = fixed_price + (per_second_price * billed_seconds)

    return total_price


async def update_liquidity_after_run(
    session: AsyncSession,
    run: Run,
    *,
    infra_cost: Optional[Decimal] = None,
    price_paid: Optional[Decimal] = None
) -> Tuple[Decimal, bool]:
    """
    Met à jour la poche de liquidité après la fin d'un run.

    Args:
        session: Session de base de données
        run: Le run terminé
        infra_cost: Coût d'infrastructure (calculé si non fourni)
        price_paid: Prix payé (calculé si non fourni)

    Returns:
        Tuple[Decimal, bool]: (delta de liquidité, fonction est safe)
            - delta > 0: contribution (prix > coût)
            - delta < 0: absorption (coût > prix)
    """
    if not run.function_id:
        return Decimal("0"), False

    # Calculer les coûts si non fournis
    if infra_cost is None:
        infra_cost = await calculate_infra_cost(session, run)

    if price_paid is None:
        price_paid = await calculate_price_paid(session, run)

    # Calculer le delta: prix - coût
    # Positif = excédent (contribution), Négatif = déficit (absorption)
    delta = price_paid - infra_cost

    # Récupérer ou créer la poche de liquidité
    liquidity = await get_or_create_liquidity(session, run.function_id)

    # Mettre à jour le run avec les infos de liquidité
    run.infra_cost_tokens = infra_cost
    run.liquidity_delta = delta
    run.liquidity_balance_snapshot = liquidity.liquidity_balance

    # Mettre à jour la poche
    liquidity.liquidity_balance = liquidity.liquidity_balance + delta
    liquidity.updated_at = utcnow()

    if delta > 0:
        # Contribution
        liquidity.total_contributed = liquidity.total_contributed + delta
        liquidity.runs_contributed_count += 1
    elif delta < 0:
        # Absorption
        liquidity.total_absorbed = liquidity.total_absorbed + abs(delta)
        liquidity.runs_absorbed_count += 1

    # Mettre à jour le statut "safe"
    liquidity.is_refund_safe = liquidity.liquidity_balance >= liquidity.safety_threshold

    await session.flush()

    return delta, liquidity.is_refund_safe


async def check_liquidity_before_run(
    session: AsyncSession,
    function_id: str,
    estimated_seconds: int,
    *,
    compute_tier: Optional[ComputeTier] = None,
    monetization: Optional[FunctionMonetization] = None
) -> Tuple[bool, Decimal, str]:
    """
    Vérifie si la liquidité est suffisante avant de lancer un run.

    Args:
        session: Session de base de données
        function_id: ID de la fonction
        estimated_seconds: Durée estimée du run en secondes
        compute_tier: Le compute tier (optionnel)
        monetization: La monetization (optionnel)

    Returns:
        Tuple[bool, Decimal, str]: (peut_lancer, marge_disponible, message)
            - peut_lancer: True si le run peut être lancé
            - marge_disponible: Combien de tokens de marge avant coupure
            - message: Message d'information
    """
    # Charger la monetization si non fournie
    if monetization is None:
        result = await session.execute(
            select(FunctionMonetization).where(
                FunctionMonetization.function_id == function_id
            )
        )
        monetization = result.scalars().first()

    if monetization is None:
        # Pas de monetization = pas de vérification de liquidité nécessaire
        return True, Decimal("0"), "no_monetization"

    # Calculer le prix estimé
    estimated_price = (
        Decimal(monetization.price_fixed_tokens or 0) +
        Decimal(monetization.price_per_second_tokens or 0) * Decimal(estimated_seconds)
    )

    # Calculer le coût estimé
    estimated_cost = Decimal("0")
    if compute_tier:
        estimated_cost = (
            Decimal(compute_tier.price_fixed_tokens or 0) +
            Decimal(compute_tier.price_per_second_tokens or 0) * Decimal(estimated_seconds)
        )

    # Récupérer la poche de liquidité
    liquidity = await get_or_create_liquidity(session, function_id)

    # Calculer la marge disponible
    # = prix estimé + liquidité disponible - coût estimé
    margin = estimated_price + liquidity.liquidity_balance - estimated_cost

    if margin >= 0:
        return True, margin, "ok"
    else:
        # Le run risque de dépasser la liquidité disponible
        # On peut quand même le lancer mais avec un avertissement
        return True, margin, "low_liquidity_warning"


async def record_liquidity_cut(
    session: AsyncSession,
    run: Run,
    reason: str = "insufficient_liquidity"
) -> None:
    """
    Enregistre qu'un run a été coupé pour cause de liquidité insuffisante.

    Args:
        session: Session de base de données
        run: Le run coupé
        reason: Raison de la coupure
    """
    run.was_cut_by_liquidity = True
    run.cancel_reason = reason
    run.cancelled_at = utcnow()

    if run.function_id:
        liquidity = await session.get(FunctionLiquidity, run.function_id)
        if liquidity:
            liquidity.runs_cut_count += 1
            liquidity.updated_at = utcnow()

    await session.flush()


async def get_liquidity_status(
    session: AsyncSession,
    function_id: str
) -> dict:
    """
    Récupère le statut de liquidité d'une fonction.

    Args:
        session: Session de base de données
        function_id: ID de la fonction

    Returns:
        dict: Statut de liquidité avec tous les détails
    """
    liquidity = await get_or_create_liquidity(session, function_id)

    return {
        "function_id": function_id,
        "liquidity_balance": float(liquidity.liquidity_balance),
        "total_contributed": float(liquidity.total_contributed),
        "total_absorbed": float(liquidity.total_absorbed),
        "safety_threshold": float(liquidity.safety_threshold),
        "is_refund_safe": liquidity.is_refund_safe,
        "runs_contributed_count": liquidity.runs_contributed_count,
        "runs_absorbed_count": liquidity.runs_absorbed_count,
        "runs_cut_count": liquidity.runs_cut_count,
        "health_ratio": (
            float(liquidity.liquidity_balance / liquidity.safety_threshold)
            if liquidity.safety_threshold > 0 else 0
        ),
    }
