# apis/gateway/services/cancel.py
"""
Run cancellation service - handles manual and automatic run interruption.
Includes billing for cancelled runs.
"""
from __future__ import annotations

import httpx
from decimal import Decimal
from datetime import datetime, timezone
from typing import Optional, Tuple
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import Run, ApiKey, User, TokenTransaction, FunctionMonetization, utcnow, emit_event
from ..config import SERVER_BASE, EDITOR_DEFAULT_PRICE_PER_SECOND

# Constants
CANCEL_REASONS = ("user", "insufficient_balance", "timeout", "error")


async def bill_cancelled_run(
    session: AsyncSession,
    run: Run,
    billed_seconds: int,
    price_fixed_tokens: int,
    price_per_second_tokens: int,
) -> Optional[int]:
    """
    Bill the user for a cancelled run based on elapsed time.

    Args:
        session: Database session
        run: The Run object
        billed_seconds: Number of seconds to bill
        price_fixed_tokens: Fixed cost in tokens
        price_per_second_tokens: Cost per second in tokens

    Returns:
        Total amount billed, or None if no billing needed
    """
    if not run.user_id or not run.tenant_id:
        return None

    # Calculate total cost
    variable_cost = price_per_second_tokens * billed_seconds
    total_cost = price_fixed_tokens + variable_cost

    if total_cost <= 0:
        return None

    # Check if we already billed this run (avoid double billing)
    existing_txn = await session.execute(
        select(TokenTransaction).where(
            TokenTransaction.run_id == run.id,
            TokenTransaction.kind == "debit_run"
        )
    )
    if existing_txn.scalars().first():
        print(f"[billing] Run {run.id} already billed, skipping")
        return None

    # Create the debit transaction
    txn = TokenTransaction(
        id=uuid4().hex,
        at=datetime.now(timezone.utc),
        kind="debit_run",
        amount=-total_cost,  # Negative for debit
        note=f"Run cancelled after {billed_seconds}s (fixed: {price_fixed_tokens}, variable: {variable_cost})",
        api_key_id=run.api_key_id,
        run_id=run.id,
        user_id=run.user_id,
        tenant_id=run.tenant_id,
    )
    session.add(txn)

    # Update user balance
    user = await session.get(User, run.user_id)
    if user:
        user.tokens_balance = (user.tokens_balance or 0) - total_cost

    print(f"[billing] Billed {total_cost} tokens for cancelled run {run.id} "
          f"(fixed={price_fixed_tokens}, {billed_seconds}s * {price_per_second_tokens}/s = {variable_cost})")

    return total_cost


async def get_user_balance(session: AsyncSession, user_id: str) -> int:
    """Get the current token balance for a user."""
    result = await session.execute(
        select(User.tokens_balance).where(User.id == user_id)
    )
    balance = result.scalar_one_or_none()
    return int(balance or 0)


async def cancel_cluster_job(cluster_job_id: str, force: bool = True) -> Tuple[bool, Optional[str]]:
    """
    Send cancellation request to the cluster.
    Returns (success, error_message).
    """
    if not cluster_job_id:
        return False, "No cluster_job_id provided"

    url = f"{SERVER_BASE}/gateway/cancel"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                url,
                json={"job_id": cluster_job_id, "force": force, "recursive": True},
                headers={"Content-Type": "application/json"},
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("cancelled", False), None
            else:
                return False, f"Cluster returned {resp.status_code}: {resp.text[:200]}"
    except httpx.ConnectError as e:
        return False, f"Connection error: {e}"
    except httpx.ReadTimeout as e:
        return False, f"Timeout: {e}"
    except Exception as e:
        return False, f"Error: {e}"


async def cancel_run(
    session: AsyncSession,
    run_id: str,
    *,
    reason: str = "user",
    user_id: Optional[str] = None,
    force: bool = True,
) -> Tuple[bool, Optional[str]]:
    """
    Cancel a run by its ID.

    Args:
        session: Database session
        run_id: The run ID to cancel
        reason: Cancellation reason ("user", "insufficient_balance", "timeout", "error")
        user_id: Optional user ID for authorization check
        force: Whether to force-kill the job

    Returns:
        (success, error_message)
    """
    run = await session.get(Run, run_id)
    if not run:
        return False, "Run not found"

    # Check if run is cancellable (not already finished)
    if run.status in ("succeeded", "failed", "cancelled", "stopped"):
        return False, f"Run already {run.status}"

    # Authorization check if user_id provided
    if user_id and run.user_id and run.user_id != user_id:
        return False, "Not authorized to cancel this run"

    # If we have a cluster job ID, try to cancel it
    cluster_cancelled = False
    cluster_error = None
    if run.cluster_job_id:
        cluster_cancelled, cluster_error = await cancel_cluster_job(run.cluster_job_id, force=force)
        if not cluster_cancelled:
            print(f"[cancel] Warning: cluster cancel failed for run {run_id}: {cluster_error}")

    # Update run status regardless of cluster result
    # (the run might have finished or the cluster might be unreachable)
    # Use "stopped" for user-initiated cancellations, "cancelled" for automatic ones
    now = utcnow()
    run.status = "stopped" if reason == "user" else "cancelled"
    run.cancelled_at = now
    run.cancel_reason = reason
    run.finished_at = run.finished_at or now

    # Calculate billed seconds up to cancellation
    if run.started_at:
        elapsed = (now - run.started_at).total_seconds()
        run.billed_seconds = max(1, int(elapsed))
    else:
        run.billed_seconds = 0

    await session.flush()

    # Get pricing info and bill the user for elapsed time
    price_fixed, price_per_sec = await get_run_pricing_info(session, run_id)
    billed_amount = None

    if run.billed_seconds > 0 and (price_fixed > 0 or price_per_sec > 0):
        billed_amount = await bill_cancelled_run(
            session,
            run,
            run.billed_seconds,
            price_fixed,
            price_per_sec,
        )
        # Store billed amount in run
        if billed_amount:
            run.billed_tokens = billed_amount

    # Emit cancellation event
    await emit_event(
        session,
        tenant_id=run.tenant_id,
        kind="run_cancelled",
        run_id=run_id,
        value={
            "reason": reason,
            "cluster_cancelled": cluster_cancelled,
            "billed_seconds": run.billed_seconds,
            "billed_amount": billed_amount,
        },
    )

    await session.commit()
    return True, None


async def check_balance_and_cancel_if_needed(
    session: AsyncSession,
    run_id: str,
    user_id: str,
    elapsed_seconds: int,
    price_per_second_tokens: int,
    price_fixed_tokens: int = 0,
) -> Tuple[bool, Optional[str]]:
    """
    Check if the user's balance is sufficient for the current run cost.
    If not, cancel the run.

    Args:
        session: Database session
        run_id: The run ID
        user_id: User ID to check balance for
        elapsed_seconds: Seconds elapsed since run started
        price_per_second_tokens: Cost per second in tokens
        price_fixed_tokens: Fixed cost in tokens

    Returns:
        (should_cancel, reason) - (True, "insufficient_balance") if cancelled
    """
    if not user_id:
        return False, None

    # Get current balance
    balance = await get_user_balance(session, user_id)

    # Calculate current cost
    variable_cost = price_per_second_tokens * elapsed_seconds
    total_cost = price_fixed_tokens + variable_cost

    # Check if balance is negative or would go negative
    projected_balance = balance - total_cost

    if projected_balance < 0:
        # Cancel the run
        success, error = await cancel_run(
            session,
            run_id,
            reason="insufficient_balance",
            user_id=user_id,
            force=True,
        )
        if success:
            print(f"[billing] Run {run_id} cancelled due to insufficient balance: "
                  f"balance={balance}, cost={total_cost}, projected={projected_balance}")
            return True, "insufficient_balance"
        else:
            print(f"[billing] Failed to cancel run {run_id}: {error}")

    return False, None


async def update_cluster_job_id(
    session: AsyncSession,
    run_id: str,
    cluster_job_id: str,
) -> bool:
    """Store the cluster job ID for a run."""
    run = await session.get(Run, run_id)
    if not run:
        return False

    run.cluster_job_id = cluster_job_id
    await session.flush()
    await session.commit()
    return True


async def get_run_pricing_info(
    session: AsyncSession,
    run_id: str,
) -> Tuple[int, int]:
    """
    Get pricing info for a run.
    Returns (price_fixed_tokens, price_per_second_tokens).

    For editor runs (no function_id), uses the default editor rate.
    """
    run = await session.get(Run, run_id)
    if not run:
        return 0, 0

    price_fixed = 0
    price_per_sec = 0

    # Check snapshot first
    if run.price_per_second_tokens_snapshot:
        price_per_sec = int(run.price_per_second_tokens_snapshot)

    # If function_id, get from monetization
    if run.function_id:
        fm = (await session.execute(
            select(FunctionMonetization).where(
                FunctionMonetization.function_id == run.function_id
            )
        )).scalars().first()
        if fm:
            price_fixed = int(fm.price_fixed_tokens or 0)
            price_per_sec = int(fm.price_per_second_tokens or 0)
    elif price_per_sec == 0:
        # Editor run without function_id - use default rate
        price_per_sec = EDITOR_DEFAULT_PRICE_PER_SECOND

    return price_fixed, price_per_sec
