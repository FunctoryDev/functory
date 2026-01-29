# core/billing.py
"""
Gestion des quotas, tokens et facturation.
"""
from __future__ import annotations

import math
from datetime import datetime
from typing import Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import SETTINGS, utcnow
from core.models import ApiKey, TokenTransaction, User, UsageLedger
from core.security import encrypt_full_api_key, generate_api_key

__all__ = [
    # Période
    "month_window",
    "seconds_between",
    # Usage
    "used_seconds_this_month",
    "check_quota",
    # Tokens
    "tokens_balance",
    "tokens_balance_cached",
    "tokens_cost_for_seconds",
    "add_token_transaction",
    "ensure_expected_tokens",
    "charge_run_tokens_if_needed",
    # API Key helpers
    "create_browser_api_key",
    "get_active_browser_key",
]


# ============================= PÉRIODE ================================


def month_window(dt: Optional[datetime] = None) -> tuple[datetime, datetime]:
    """Retourne le début et la fin du mois courant."""
    now = dt or utcnow()
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start.month < 12:
        end = start.replace(month=start.month + 1)
    else:
        end = start.replace(year=start.year + 1, month=1)
    return start, end


def seconds_between(a: Optional[datetime], b: Optional[datetime]) -> int:
    """Calcule le nombre de secondes entre deux datetimes."""
    if not a or not b:
        return 0
    return max(0, int((b - a).total_seconds()))


# ============================= USAGE ==================================


async def used_seconds_this_month(session: AsyncSession, api_key_id: str) -> int:
    """Retourne le nombre de secondes utilisées ce mois-ci."""
    start, end = month_window()
    q = select(func.coalesce(func.sum(UsageLedger.seconds), 0)).where(
        UsageLedger.api_key_id == api_key_id,
        UsageLedger.at >= start,
        UsageLedger.at < end,
    )
    val = (await session.execute(q)).scalar_one()
    return int(val or 0)


async def check_quota(
    session: AsyncSession,
    key: ApiKey,
    expected_seconds_hint: Optional[int] = None,
) -> Tuple[bool, int, int]:
    """Vérifie si le quota mensuel permet l'utilisation."""
    used = await used_seconds_this_month(session, key.id)
    allowed = int(key.monthly_seconds)
    if expected_seconds_hint is None:
        return (used < allowed), used, allowed
    return (used + max(0, int(expected_seconds_hint)) <= allowed), used, allowed


# ============================= TOKENS =================================


async def tokens_balance(session: AsyncSession, user_id: str) -> int:
    """Calcule le solde de tokens (somme des transactions)."""
    q = select(func.coalesce(func.sum(TokenTransaction.amount), 0)).where(
        TokenTransaction.user_id == user_id
    )
    val = (await session.execute(q)).scalar_one()
    return int(val or 0)


async def tokens_balance_cached(session: AsyncSession, user_id: str) -> int:
    """Retourne le solde de tokens en cache."""
    u = (
        await session.execute(select(User.balance_cached).where(User.id == user_id))
    ).scalar_one_or_none()
    return int(u or 0)


def tokens_cost_for_seconds(seconds: int) -> int:
    """Calcule le coût en tokens pour une durée donnée."""
    rate = SETTINGS.token_rate_per_second
    return int(math.ceil(max(0, seconds) * rate))


async def add_token_transaction(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: str,
    api_key_id: Optional[str],
    run_id: Optional[str],
    kind: str,  # 'credit' | 'debit_run' | 'refund' | 'adjustment' | 'credit_creator'
    amount: int,  # >0 crédit, <0 débit
    note: Optional[str] = None,
) -> TokenTransaction:
    """Crée une transaction de tokens et met à jour le cache utilisateur."""
    txn = TokenTransaction(
        tenant_id=tenant_id,
        user_id=user_id,
        api_key_id=api_key_id,
        run_id=run_id,
        kind=kind,
        amount=amount,
        note=note,
    )
    await session.flush()

    # Mise à jour du cache utilisateur
    user_row = (
        await session.execute(select(User).where(User.id == user_id).with_for_update())
    ).scalars().first()

    if not user_row:
        raise HTTPException(400, "User introuvable pour mise à jour du solde.")

    user_row.balance_cached = int(user_row.balance_cached or 0) + int(amount)
    await session.flush()

    return txn


async def ensure_expected_tokens(
    session: AsyncSession, key: ApiKey, expected_seconds: int
) -> Tuple[int, int]:
    """Vérifie que l'utilisateur a assez de tokens."""
    if not key.user_id:
        raise HTTPException(
            400,
            "Cette clé API n'est pas rattachée à un utilisateur. Recréez une clé liée à votre compte.",
        )
    needed = tokens_cost_for_seconds(expected_seconds if expected_seconds is not None else 0)
    bal = await tokens_balance(session, key.user_id)
    if needed > bal:
        raise HTTPException(402, f"Solde tokens insuffisant: nécessaire={needed}, solde={bal}.")
    return needed, bal


async def charge_run_tokens_if_needed(session: AsyncSession, run) -> None:
    """Débite les tokens pour un run terminé (si pas déjà fait)."""
    from core.models import Run  # Import local pour éviter circular import

    if not (run and run.finished_at and run.billed_seconds is not None):
        return

    # Vérifie si déjà débité
    exists = (
        await session.execute(
            select(TokenTransaction.id).where(
                TokenTransaction.run_id == run.id, TokenTransaction.kind == "debit_run"
            )
        )
    ).scalars().first()

    if exists:
        if run.billed_tokens is None:
            run.billed_tokens = tokens_cost_for_seconds(run.billed_seconds)
            await session.commit()
        return

    if not run.api_key_id:
        return

    ak: ApiKey | None = await session.get(ApiKey, run.api_key_id)
    if not ak or not ak.user_id:
        return

    cost = tokens_cost_for_seconds(run.billed_seconds)
    txn = await add_token_transaction(
        session,
        tenant_id=run.tenant_id,
        user_id=ak.user_id,
        api_key_id=ak.id,
        run_id=run.id,
        kind="debit_run",
        amount=-cost,
        note=f"Débit run ({run.deployment_name}) {run.billed_seconds}s @ {SETTINGS.token_rate_per_second} µtok/s",
    )
    session.add(txn)
    run.billed_tokens = cost
    await session.flush()


# ============================= API KEY HELPERS ========================


async def create_browser_api_key(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: str,
    monthly_seconds: Optional[int] = None,
    expires_at: Optional[datetime] = None,
) -> tuple[ApiKey, str]:
    """Crée une clé API dédiée à l'usage navigateur."""
    full, prefix, last4, h = generate_api_key()
    key = ApiKey(
        tenant_id=tenant_id,
        user_id=user_id,
        name="browser",
        prefix=prefix,
        last4=last4,
        hash=h,
        active=True,
        monthly_seconds=int(monthly_seconds or SETTINGS.default_monthly_seconds),
        expires_at=expires_at,
        enc_value=encrypt_full_api_key(full),
    )
    session.add(key)
    await session.flush()
    return key, full


async def get_active_browser_key(
    session: AsyncSession, *, user_id: str
) -> Optional[ApiKey]:
    """Récupère la clé API browser active d'un utilisateur."""
    return (
        (
            await session.execute(
                select(ApiKey)
                .where(
                    ApiKey.user_id == user_id,
                    ApiKey.name == "browser",
                    ApiKey.active == True,  # noqa: E712
                )
                .order_by(ApiKey.created_at.desc())
            )
        )
        .scalars()
        .first()
    )
