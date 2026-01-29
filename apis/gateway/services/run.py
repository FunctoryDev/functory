# apis/gateway/services/run.py
"""
Run management service - create, start, finish runs.
"""
from __future__ import annotations

import math
import os
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    Run, ApiKey, Function, FunctionMonetization, FunctionLiquidity, ComputeTier,
    utcnow, emit_event, charge_run_tokens_if_needed,
    tokens_cost_for_seconds, settle_monetization_for_run,
)
from ..config import EXECUTOR_DEFAULT
from .liquidity import (
    get_or_create_liquidity,
    calculate_infra_cost,
    calculate_price_paid,
    update_liquidity_after_run,
    check_liquidity_before_run,
)


def current_parent_run_id() -> Optional[str]:
    """Get parent run ID from environment (Windmill integration)."""
    for k in ("WINDMILL_JOB_ID", "WM_JOB_ID", "WINDMILL_RUN_ID", "WM_RUN_ID"):
        v = os.getenv(k)
        if v:
            return v
    return None


def affinity_for_parent(parent_job_id: Optional[str]) -> str:
    """Generate affinity group for a parent job."""
    return f"job-{parent_job_id}" if parent_job_id else f"job-{uuid.uuid4().hex[:8]}"


def resolve_executor(request: Optional[Request], body: Dict[str, Any]) -> str:
    """
    Resolve which executor to use.
    Priority: ?backend=... > Header X-Executor > body.executor > EXECUTOR_DEFAULT
    """
    try:
        q = (request.query_params.get("backend") if request else None)
    except Exception:
        q = None
    h = (request.headers.get("X-Executor") if request else None)
    b = (body.get("executor") if isinstance(body, dict) else None)
    ex = (q or h or b or EXECUTOR_DEFAULT or "cluster").strip().lower()
    return "modal" if ex == "modal" else "cluster"


async def create_run(
    session: AsyncSession,
    *,
    key: ApiKey,
    body: Dict[str, Any],
    request: Optional[Request] = None
) -> Run:
    """Create a new run record in the database."""
    deployment_name = (
        (isinstance(body, dict) and (body.get("deployment_name") or body.get("name")))
        or "gateway.submit"
    )

    params = dict(body) if isinstance(body, dict) else {}
    executor = resolve_executor(request, body if isinstance(body, dict) else {})
    params["_executor"] = executor

    run = Run(
        tenant_id=key.tenant_id,
        api_key_id=key.id,
        user_id=key.user_id,
        deployment_name=str(deployment_name),
        parameters=params,
        status="submitted",
        submitted_at=utcnow(),
    )

    if isinstance(body, dict):
        fn_id = body.get("function_id") or body.get("functionId")
        fv_id = body.get("function_version_id") or body.get("functionVersionId")

        if isinstance(fn_id, str) and fn_id.strip():
            _v = str(fn_id).strip()
            if len(_v) <= 36:
                run.function_id = _v
            else:
                print(f"[debug] create_run: ignoring function_id too long ({len(_v)} > 36)")

        if isinstance(fv_id, str) and fv_id.strip():
            _v = str(fv_id).strip()
            if len(_v) <= 36:
                run.function_version_id = _v
            else:
                print(f"[debug] create_run: ignoring function_version_id too long ({len(_v)} > 36)")

        ed_pid = body.get("editor_project_id") or body.get("editorProjectId")
        if ed_pid:
            run.editor_project_id = str(ed_pid)
            try:
                run.parameters["editor_project_id"] = str(ed_pid)
            except Exception:
                pass

        if run.function_id:
            fm = (await session.execute(
                select(FunctionMonetization).where(FunctionMonetization.function_id == run.function_id)
            )).scalars().first()
            if fm:
                try:
                    run.price_per_second_tokens_snapshot = int(Decimal(fm.price_per_second_tokens or 0))
                except Exception:
                    run.price_per_second_tokens_snapshot = int(fm.price_per_second_tokens or 0)
                run.creator_share_pct_snapshot = int(fm.creator_share_pct or 0)

            # 💧 Snapshot de la liquidité pour les runs commerciaux
            is_monetized = bool(
                fm and (
                    (getattr(fm, "price_per_second_tokens", 0) or 0) > 0 or
                    (getattr(fm, "price_fixed_tokens", 0) or 0) > 0
                )
            )
            if is_monetized:
                try:
                    liquidity = await get_or_create_liquidity(session, run.function_id)
                    run.liquidity_balance_snapshot = liquidity.liquidity_balance
                except Exception as _e:
                    print(f"[liquidity] failed to snapshot liquidity for run: {_e}")

    session.add(run)
    await session.flush()
    await emit_event(session, tenant_id=key.tenant_id, kind="run_submitted", run_id=run.id)
    await session.commit()
    return run


async def mark_started(session: AsyncSession, run_id: str, tenant_id: str) -> None:
    """Mark a run as started."""
    run = await session.get(Run, run_id)
    if not run:
        return

    if run.started_at is None:
        run.status = "started"
        run.started_at = utcnow()
        await emit_event(session, tenant_id=tenant_id, kind="run_started", run_id=run_id)
        await session.flush()
        await session.commit()


async def mark_finished(
    session: AsyncSession,
    run_id: str,
    tenant_id: str,
    *,
    ok: bool,
    error: Optional[str] = None
) -> None:
    """Mark a run as finished and handle billing."""
    run = await session.get(Run, run_id)
    if not run:
        return

    now = utcnow()
    if run.finished_at is None:
        run.finished_at = now

    if error:
        run.error = (str(error) or "")[:500]

    run.status = "succeeded" if ok else "failed"

    base = run.started_at or getattr(run, "submitted_at", None)
    secs = 0
    if base and run.finished_at:
        secs = int(math.ceil((run.finished_at - base).total_seconds()))
        secs = max(1, secs) if ok else max(0, secs)

    prev_secs = int(run.billed_seconds or 0)
    run.billed_seconds = max(prev_secs, secs)
    await session.flush()

    # ComputeTier handling
    compute_tier: Optional[ComputeTier] = None
    compute_price_per_second = Decimal("0")
    compute_fixed_tokens = Decimal("0")

    try:
        if getattr(run, "compute_tier_id", None):
            compute_tier = await session.get(ComputeTier, run.compute_tier_id)

        if compute_tier is not None:
            compute_price_per_second = Decimal(compute_tier.price_per_second_tokens or 0)
            compute_fixed_tokens = Decimal(compute_tier.price_fixed_tokens or 0)

            try:
                run.parameters = dict(run.parameters or {})
                run.parameters.update({
                    "_compute_tier_id": compute_tier.id,
                    "_compute_tier_key": compute_tier.key,
                    "_compute_price_per_second_tokens": float(compute_price_per_second),
                    "_compute_fixed_tokens": float(compute_fixed_tokens),
                })
            except Exception:
                pass

            await session.flush()
    except Exception as _e:
        print(f"[billing] failed to load ComputeTier for run {run.id}: {_e}")
        compute_tier = None
        compute_price_per_second = Decimal("0")
        compute_fixed_tokens = Decimal("0")

    # Check if monetized
    is_monetized = False
    try:
        if run.function_id:
            fm = (await session.execute(
                select(FunctionMonetization).where(FunctionMonetization.function_id == run.function_id)
            )).scalars().first()
            is_monetized = bool(
                fm and (
                    (getattr(fm, "price_per_second_tokens", 0) or 0) > 0 or
                    (getattr(fm, "price_fixed_tokens", 0) or 0) > 0
                )
            )
    except Exception:
        is_monetized = False

    # Check if owner
    is_owner = False
    try:
        if run.api_key_id and run.function_id:
            ak = await session.get(ApiKey, run.api_key_id)
            created_by = (await session.execute(
                select(Function.created_by).where(Function.id == run.function_id)
            )).scalar_one_or_none()
            is_owner = bool(ak and created_by and ak.user_id == created_by)
    except Exception:
        is_owner = False

    # Compute billing
    compute_tokens = 0
    billed_s = int(run.billed_seconds or 0)

    def _compute_tokens_from_tier() -> int:
        if compute_tier is None or billed_s <= 0:
            return 0

        per_s = compute_price_per_second if compute_price_per_second is not None else Decimal("0")
        fixed = compute_fixed_tokens if compute_fixed_tokens is not None else Decimal("0")

        total = Decimal("0")
        if fixed > 0:
            total += fixed
        if per_s > 0 and billed_s > 0:
            total += per_s * Decimal(billed_s)

        # Note: les prix sont déjà en tokens (divisés par 1000 via migration f8c2d1e3a9b5)
        # Ne PAS multiplier par MICROTOKENS_FACTOR ici
        return max(0, int(math.ceil(float(total))))

    if (not is_monetized) or is_owner:
        if compute_tier is not None:
            compute_tokens = _compute_tokens_from_tier()
            try:
                run.billed_tokens = int(compute_tokens or 0)
                await session.flush()
            except Exception as _e:
                print(f"[billing] failed to assign billed_tokens from ComputeTier for run {run.id}: {_e}")
        else:
            await charge_run_tokens_if_needed(session, run)
            compute_tokens = int(run.billed_tokens or 0)
    else:
        if compute_tier is not None:
            compute_tokens = _compute_tokens_from_tier()
        else:
            compute_tokens = tokens_cost_for_seconds(int(run.billed_seconds or 0))

    # Monetization settlement
    price_tokens = 0
    creator_tokens = 0
    if ok and run.api_key_id and is_monetized and (not is_owner):
        try:
            price_tokens, creator_tokens = await settle_monetization_for_run(
                session, run, extra_compute_tokens=int(compute_tokens or 0)
            )
        except Exception as _e:
            print(f"[billing] monetization settle failed for run {run.id}: {_e}")

    if ok and is_monetized and (not is_owner):
        try:
            run.billed_tokens = int(price_tokens or 0)
            await session.flush()
        except Exception:
            pass

    # 💧 Mise à jour de la poche de liquidité pour les runs commerciaux réussis
    liquidity_delta = Decimal("0")
    is_function_safe = False
    if ok and is_monetized and (not is_owner) and run.function_id:
        try:
            # Calculer le coût d'infrastructure basé sur le compute tier
            infra_cost = Decimal("0")
            if compute_tier is not None:
                infra_cost = compute_fixed_tokens + (compute_price_per_second * Decimal(billed_s))

            # Calculer le prix payé basé sur la monetization
            price_paid = Decimal(price_tokens or 0)

            # Mettre à jour la liquidité
            liquidity_delta, is_function_safe = await update_liquidity_after_run(
                session, run,
                infra_cost=infra_cost,
                price_paid=price_paid
            )

            print(f"[liquidity] run {run_id}: delta={liquidity_delta}, safe={is_function_safe}")
        except Exception as _e:
            print(f"[liquidity] failed to update liquidity for run {run_id}: {_e}")

    await emit_event(
        session, tenant_id=tenant_id,
        kind="run_succeeded" if ok else "run_failed",
        run_id=run_id,
        value={
            "billed_seconds": int(run.billed_seconds or 0),
            "billed_tokens": int(run.billed_tokens or 0),
            "price_tokens": int(price_tokens or 0),
            "creator_tokens": int(creator_tokens or 0),
            "liquidity_delta": float(liquidity_delta),
            "is_function_safe": is_function_safe,
        },
    )
    await session.commit()
