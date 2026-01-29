# core/helpers.py
"""
Helpers et utilitaires divers.
- Visibility
- Analytics
- Monetization
- Runtime Environment
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Literal, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.billing import add_token_transaction
from core.config import UTC, utcnow
from core.models import (
    AnalyticEvent,
    ApiKey,
    DailyFunctionStats,
    Function,
    FunctionMonetization,
    FunctionVersion,
    RuntimeEnvironment,
    TokenTransaction,
)

__all__ = [
    # Visibility
    "Visibility",
    "normalize_visibility_db_to_api",
    "is_public",
    # Function helpers
    "latest_version_for_function",
    "count_examples",
    "latest_in_list",
    # Analytics
    "day_floor",
    "emit_event",
    "upsert_daily_stats_by_event",
    # Monetization
    "compute_price_tokens_for_run",
    "debit_price_tokens_if_needed",
    "credit_creator_if_monetized",
    "settle_monetization_for_run",
    # Runtime Environment
    "norm_dep_item",
    "norm_dep_list",
    "compute_runtime_env_hash",
    "get_or_create_runtime_env",
]

# ============================= VISIBILITY =============================

Visibility = Literal["private", "monetized", "unlisted"]


def normalize_visibility_db_to_api(s: Optional[str]) -> Visibility:
    """Normalise la visibilité de la DB vers l'API."""
    if not s:
        return "private"
    s = s.strip().lower()
    if s in ("open_source", "source_available", "monetized", "public"):
        return "monetized"
    if s in ("unlisted",):
        return "unlisted"
    return "private"


def is_public(fn: "Function") -> bool:
    """Vérifie si une fonction est publique."""
    return normalize_visibility_db_to_api(fn.visibility) == "monetized"


# ============================= FUNCTION HELPERS =======================


async def latest_version_for_function(
    session: AsyncSession, function_id: str
) -> Optional[FunctionVersion]:
    """Récupère la dernière version d'une fonction."""
    return (
        await session.execute(
            select(FunctionVersion)
            .where(FunctionVersion.function_id == function_id)
            .order_by(FunctionVersion.created_at.desc())
        )
    ).scalars().first()


async def count_examples(session: AsyncSession, function_version_id: str) -> int:
    """Compte le nombre d'exemples pour une version."""
    from core.models import FunctionExample

    q = select(func.count(FunctionExample.id)).where(
        FunctionExample.function_version_id == function_version_id
    )
    try:
        return int((await session.execute(q)).scalar_one() or 0)
    except Exception:
        return 0


def latest_in_list(versions: List[FunctionVersion]) -> Optional[FunctionVersion]:
    """Retourne la première version d'une liste (la plus récente)."""
    return versions[0] if versions else None


# ============================= ANALYTICS ==============================


def day_floor(dt: datetime) -> datetime:
    """Retourne le début du jour (00:00 UTC)."""
    return dt.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=UTC)


async def emit_event(
    session: AsyncSession,
    *,
    tenant_id: str,
    kind: str,
    actor_user_id: Optional[str] = None,
    function_id: Optional[str] = None,
    function_version_id: Optional[str] = None,
    run_id: Optional[str] = None,
    value: Optional[dict] = None,
    ip_hash: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AnalyticEvent:
    """Émet un événement analytique."""
    evt = AnalyticEvent(
        tenant_id=tenant_id,
        kind=kind,
        actor_user_id=actor_user_id,
        function_id=function_id,
        function_version_id=function_version_id,
        run_id=run_id,
        value_json=value or {},
        ip_hash=ip_hash,
        user_agent=user_agent,
    )
    session.add(evt)
    await session.flush()
    await upsert_daily_stats_by_event(session, evt)
    return evt


async def upsert_daily_stats_by_event(session: AsyncSession, evt: AnalyticEvent) -> None:
    """Met à jour les stats journalières basées sur un événement."""
    if not evt.function_id:
        return

    day = day_floor(evt.at or utcnow())
    row = (
        await session.execute(
            select(DailyFunctionStats).where(
                DailyFunctionStats.day == day,
                DailyFunctionStats.tenant_id == evt.tenant_id,
                DailyFunctionStats.function_id == evt.function_id,
            )
        )
    ).scalars().first()

    if not row:
        row = DailyFunctionStats(
            day=day,
            tenant_id=evt.tenant_id,
            function_id=evt.function_id,
            function_version_id=evt.function_version_id or None,
        )
        session.add(row)

    if evt.kind == "function_view":
        row.views += 1
    elif evt.kind == "run_submitted":
        row.runs_submitted += 1
    elif evt.kind == "run_started":
        row.runs_started += 1
    elif evt.kind == "run_failed":
        row.runs_failed += 1
    elif evt.kind == "run_succeeded":
        row.runs_succeeded += 1
        bs = int(evt.value_json.get("billed_seconds", 0) or 0)
        tb = int(evt.value_json.get("billed_tokens", 0) or 0)
        tc = int(evt.value_json.get("creator_tokens", 0) or 0)
        row.seconds_billed += max(0, bs)
        row.tokens_billed += max(0, tb)
        row.tokens_creator += max(0, tc)
    elif evt.kind == "rate":
        rating = int(evt.value_json.get("rating", 0) or 0)
        if 1 <= rating <= 5:
            row.rating_sum += rating
            row.rating_count += 1

    await session.flush()


# ============================= MONETIZATION ===========================


async def compute_price_tokens_for_run(
    session: AsyncSession, run
) -> tuple[int, int, int]:
    """
    Calcule (total_price_tokens, price_per_second_snapshot, creator_share_pct_snapshot)
    pour un run rattaché à une fonction monétisée.

    Supporte deux modes de pricing:
    - "fixed": prix basé sur price_fixed_tokens + price_per_second_tokens * billed_seconds
    - "dynamic": prix calculé par le script pricing_code avec les inputs du run
    """
    if not run or not run.function_id:
        return (0, 0, 0)

    billed_seconds = int(run.billed_seconds or 0)
    if billed_seconds < 0:
        billed_seconds = 0

    fn = (
        await session.execute(select(Function).where(Function.id == run.function_id))
    ).scalars().first()

    if not fn or normalize_visibility_db_to_api(fn.visibility) != "monetized":
        return (0, 0, 0)

    fm = (
        await session.execute(
            select(FunctionMonetization).where(
                FunctionMonetization.function_id == run.function_id
            )
        )
    ).scalars().first()

    if not fm:
        return (0, 0, 0)

    share_pct = run.creator_share_pct_snapshot
    if share_pct is None:
        share_pct = int(fm.creator_share_pct or 0)

    # Check pricing mode
    pricing_mode = getattr(fm, "pricing_mode", None) or "fixed"

    if pricing_mode == "dynamic" and getattr(fm, "pricing_code", None):
        # Dynamic pricing: execute pricing script with run inputs
        try:
            from services.dynamic_pricing import calculate_dynamic_price

            # Get inputs from run parameters (exclude internal _* keys)
            run_params = run.parameters or {}
            inputs = {k: v for k, v in run_params.items() if not k.startswith("_")}

            result = await calculate_dynamic_price(
                pricing_code=fm.pricing_code,
                inputs=inputs,
                pricing_description=fm.pricing_description,
            )

            if result.get("success"):
                total_price_tokens = int(result.get("price_tokens", 0))
                # For dynamic pricing, price_per_second is not used
                return (total_price_tokens, 0, int(share_pct or 0))
            else:
                # If dynamic pricing fails, log error and fall back to 0
                print(f"[billing] Dynamic pricing failed for run {run.id}: {result.get('error')}")
                return (0, 0, int(share_pct or 0))
        except Exception as e:
            print(f"[billing] Dynamic pricing exception for run {run.id}: {e}")
            return (0, 0, int(share_pct or 0))
    else:
        # Fixed pricing: use price_fixed_tokens + price_per_second_tokens
        per_s = run.price_per_second_tokens_snapshot
        if per_s is None:
            per_s = int(Decimal(fm.price_per_second_tokens or 0))

        price_fixed = Decimal(fm.price_fixed_tokens or 0)
        price_per_s = Decimal(per_s or 0)

        fixed_tokens = int(math.ceil(float(price_fixed))) if price_fixed > 0 else 0
        variable_tokens = (
            int(math.ceil(float(price_per_s * Decimal(billed_seconds))))
            if price_per_s > 0
            else 0
        )
        total_price_tokens = fixed_tokens + variable_tokens

        return (total_price_tokens, int(per_s or 0), int(share_pct or 0))


async def debit_price_tokens_if_needed(
    session: AsyncSession,
    run,
    extra_compute_tokens: int = 0,
) -> int:
    """
    Débite l'acheteur en UNE SEULE ligne ('debit_price').
    Retourne le total débité.
    """
    price_public_tokens, _, _ = await compute_price_tokens_for_run(session, run)
    price_public_tokens = int(price_public_tokens or 0)

    compute_tokens = max(0, int(extra_compute_tokens or 0))
    total_debit = price_public_tokens + compute_tokens

    # Snapshot pour UI
    try:
        ak: ApiKey | None = (
            await session.get(ApiKey, run.api_key_id) if run.api_key_id else None
        )
        creator_user_id = (
            await session.execute(
                select(Function.created_by).where(Function.id == run.function_id)
            )
        ).scalar_one_or_none()
        is_owner = bool(ak and creator_user_id and ak.user_id == creator_user_id)

        price_public_paid_tokens = 0 if is_owner else int(price_public_tokens)

        run.price_public_tokens = int(price_public_tokens)
        run.price_public_paid_tokens = int(price_public_paid_tokens)
        run.owner_discount_tokens = int(price_public_tokens - price_public_paid_tokens)

        run.parameters.update(
            {
                "_price_public_tokens": int(price_public_tokens),
                "_price_public_paid_tokens": int(price_public_paid_tokens),
                "_owner_discount_tokens": int(price_public_tokens - price_public_paid_tokens),
            }
        )
        await session.flush()
    except Exception:
        pass

    if total_debit <= 0:
        return 0

    # Idempotence
    exists = (
        await session.execute(
            select(TokenTransaction.id).where(
                TokenTransaction.run_id == run.id,
                TokenTransaction.kind == "debit_price",
            )
        )
    ).scalars().first()

    if exists:
        return 0

    if not run.api_key_id:
        return 0

    ak: ApiKey | None = await session.get(ApiKey, run.api_key_id)
    if not ak or not ak.user_id:
        return 0

    txn = await add_token_transaction(
        session,
        tenant_id=run.tenant_id,
        user_id=ak.user_id,
        api_key_id=ak.id,
        run_id=run.id,
        kind="debit_price",
        amount=-int(total_debit),
        note=(
            f"Prix fonction + compute pour run {run.deployment_name} "
            f"(price={price_public_tokens}, compute={compute_tokens})"
        ),
    )
    session.add(txn)
    await session.flush()
    return int(total_debit)


async def credit_creator_if_monetized(session: AsyncSession, run) -> int:
    """Crédite le créateur de sa part du prix total."""
    total_price_tokens, _, share_pct = await compute_price_tokens_for_run(session, run)

    if total_price_tokens <= 0 or share_pct <= 0:
        return 0

    # Idempotence
    exists = (
        await session.execute(
            select(TokenTransaction.id).where(
                TokenTransaction.run_id == run.id,
                TokenTransaction.kind == "credit_creator",
            )
        )
    ).scalars().first()

    if exists:
        return 0

    fn = (
        await session.execute(select(Function).where(Function.id == run.function_id))
    ).scalars().first()

    creator_user_id = fn.created_by if fn else None
    if not creator_user_id:
        return 0

    creator_tokens = (int(total_price_tokens) * int(min(max(share_pct, 0), 100))) // 100
    if creator_tokens <= 0:
        return 0

    txn = await add_token_transaction(
        session,
        tenant_id=run.tenant_id,
        user_id=creator_user_id,
        api_key_id=None,
        run_id=run.id,
        kind="credit_creator",
        amount=int(creator_tokens),
        note=f"Revenus auteur {run.deployment_name} (part {share_pct}% du prix total)",
    )
    session.add(txn)
    await session.flush()
    return int(creator_tokens)


async def settle_monetization_for_run(
    session: AsyncSession,
    run,
    extra_compute_tokens: int = 0,
) -> tuple[int, int]:
    """
    Exécute en chaîne le débit acheteur et le crédit créateur.
    Retourne (total_debit_tokens, creator_tokens).
    """
    total_debit_tokens = await debit_price_tokens_if_needed(
        session, run, extra_compute_tokens=extra_compute_tokens
    )
    creator_tokens = await credit_creator_if_monetized(session, run)
    return int(total_debit_tokens), int(creator_tokens)


# ============================= RUNTIME ENVIRONMENT ====================


def norm_dep_item(x: Any) -> dict:
    """Normalise un item de dépendance en dict {"name": str, "version": Optional[str]}."""
    if isinstance(x, dict):
        name = str(x.get("name", "")).strip()
        ver = (
            None
            if x.get("version") in (None, "", "null")
            else str(x.get("version")).strip()
        )
        return {"name": name, "version": ver}
    if isinstance(x, str):
        s = x.strip()
        if "==" in s:
            n, v = s.split("==", 1)
            return {"name": n.strip(), "version": v.strip()}
        return {"name": s, "version": None}
    return {"name": str(x), "version": None}


def norm_dep_list(xs: Any) -> list[dict]:
    """Normalise une liste de dépendances."""
    arr = xs if isinstance(xs, list) else []
    norm = [norm_dep_item(x) for x in arr]
    norm.sort(
        key=lambda d: (
            d.get("name", ""),
            d.get("version") is None,
            d.get("version") or "",
        )
    )
    return norm


def compute_runtime_env_hash(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
) -> str:
    """SHA-256 sur JSON trié du quadruplet (lang, version, deps_lang, deps_cli)."""
    payload = {
        "lang": str(lang).strip().lower(),
        "lang_version": str(lang_version).strip(),
        "deps_lang": norm_dep_list(deps_lang or []),
        "deps_cli": norm_dep_list(deps_cli or []),
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


async def get_or_create_runtime_env(
    session: AsyncSession,
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
    modal_env: str = "main",
) -> tuple[RuntimeEnvironment, bool]:
    """
    Lookup par build_hash. Crée une ligne 'pending' si absente.
    Retourne (row, created).
    """
    bh = compute_runtime_env_hash(
        lang=lang, lang_version=lang_version, deps_lang=deps_lang, deps_cli=deps_cli
    )
    row = (
        await session.execute(
            select(RuntimeEnvironment).where(RuntimeEnvironment.build_hash == bh)
        )
    ).scalars().first()

    if row:
        row.last_used_at = utcnow()
        await session.flush()
        return row, False

    row = RuntimeEnvironment(
        lang=str(lang).strip().lower(),
        lang_version=str(lang_version).strip(),
        deps_lang=norm_dep_list(deps_lang or []),
        deps_cli=norm_dep_list(deps_cli or []),
        build_hash=bh,
        modal_env=str(modal_env).strip() or "main",
        build_status="pending",
        created_at=utcnow(),
        last_used_at=utcnow(),
    )
    session.add(row)
    await session.flush()
    return row, True
