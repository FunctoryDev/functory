# services/saas/subscription_service.py
"""
Subscription management service for SaaS products.
Handles subscription CRUD, usage tracking, and limit checking.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import utcnow
from core.models.base import new_uuid
from core.models.saas import (
    SaasSubscription,
    SaasPlan,
    SaasPlanLimit,
    SaasUsage,
)


async def get_user_subscription(
    session: AsyncSession,
    user_id: str,
    saas_id: str,
) -> Optional[SaasSubscription]:
    """
    Get a user's subscription to a SaaS product.

    Args:
        session: Database session
        user_id: User ID
        saas_id: SaaS product ID

    Returns:
        SaasSubscription if found, None otherwise
    """
    result = await session.execute(
        select(SaasSubscription).where(
            and_(
                SaasSubscription.user_id == user_id,
                SaasSubscription.saas_id == saas_id,
            )
        )
    )
    return result.scalars().first()


async def create_subscription(
    session: AsyncSession,
    user_id: str,
    saas_id: str,
    plan_id: str,
    stripe_customer_id: Optional[str] = None,
    stripe_subscription_id: Optional[str] = None,
    status: str = "active",
    current_period_start: Optional[datetime] = None,
    current_period_end: Optional[datetime] = None,
) -> SaasSubscription:
    """
    Create a new subscription for a user to a SaaS plan.

    Args:
        session: Database session
        user_id: User ID
        saas_id: SaaS product ID
        plan_id: Plan ID to subscribe to
        stripe_customer_id: Stripe customer ID (optional)
        stripe_subscription_id: Stripe subscription ID (optional)
        status: Subscription status (default: "active")
        current_period_start: Period start (optional)
        current_period_end: Period end (optional)

    Returns:
        Created SaasSubscription
    """
    subscription = SaasSubscription(
        id=new_uuid(),
        user_id=user_id,
        saas_id=saas_id,
        plan_id=plan_id,
        stripe_customer_id=stripe_customer_id,
        stripe_subscription_id=stripe_subscription_id,
        status=status,
        current_period_start=current_period_start or utcnow(),
        current_period_end=current_period_end,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(subscription)
    return subscription


async def update_subscription_from_stripe(
    session: AsyncSession,
    stripe_subscription_id: str,
    status: str,
    current_period_start: Optional[datetime] = None,
    current_period_end: Optional[datetime] = None,
    plan_id: Optional[str] = None,
) -> Optional[SaasSubscription]:
    """
    Update a subscription based on Stripe webhook data.

    Args:
        session: Database session
        stripe_subscription_id: Stripe subscription ID
        status: New subscription status
        current_period_start: Period start from Stripe
        current_period_end: Period end from Stripe
        plan_id: New plan ID if changed

    Returns:
        Updated subscription if found, None otherwise
    """
    result = await session.execute(
        select(SaasSubscription).where(
            SaasSubscription.stripe_subscription_id == stripe_subscription_id
        )
    )
    subscription = result.scalars().first()

    if not subscription:
        return None

    subscription.status = status
    subscription.updated_at = utcnow()

    if current_period_start:
        subscription.current_period_start = current_period_start
    if current_period_end:
        subscription.current_period_end = current_period_end
    if plan_id:
        subscription.plan_id = plan_id

    return subscription


async def get_plan_limit(
    session: AsyncSession,
    plan_id: str,
    function_id: str,
) -> Optional[int]:
    """
    Get the call limit for a function in a plan.

    Args:
        session: Database session
        plan_id: Plan ID
        function_id: Function ID

    Returns:
        Max calls per month (-1 for unlimited), None if no limit defined
    """
    result = await session.execute(
        select(SaasPlanLimit).where(
            and_(
                SaasPlanLimit.plan_id == plan_id,
                SaasPlanLimit.function_id == function_id,
            )
        )
    )
    limit = result.scalars().first()
    return limit.max_calls_per_month if limit else None


async def get_current_usage(
    session: AsyncSession,
    subscription_id: str,
    function_id: str,
) -> int:
    """
    Get current month's usage for a function.

    Args:
        session: Database session
        subscription_id: Subscription ID
        function_id: Function ID

    Returns:
        Number of calls made this month
    """
    now = utcnow()
    result = await session.execute(
        select(SaasUsage).where(
            and_(
                SaasUsage.subscription_id == subscription_id,
                SaasUsage.function_id == function_id,
                SaasUsage.period_year == now.year,
                SaasUsage.period_month == now.month,
            )
        )
    )
    usage = result.scalars().first()
    return usage.call_count if usage else 0


async def check_usage_limit(
    session: AsyncSession,
    subscription: SaasSubscription,
    function_id: str,
) -> Tuple[bool, int, int]:
    """
    Check if a subscription has remaining quota for a function.

    Args:
        session: Database session
        subscription: User's subscription
        function_id: Function to check

    Returns:
        Tuple of (allowed, current_usage, limit)
        - allowed: True if call is allowed
        - current_usage: Current call count this month
        - limit: Max calls allowed (-1 for unlimited)
    """
    # Get the limit for this function in this plan
    limit = await get_plan_limit(session, subscription.plan_id, function_id)

    # If no limit defined, check if there's a default in the plan
    if limit is None:
        # Default: allow 100 calls if no limit is defined
        limit = 100

    # -1 means unlimited
    if limit == -1:
        return (True, 0, -1)

    # Get current usage
    current = await get_current_usage(session, subscription.id, function_id)

    return (current < limit, current, limit)


async def increment_usage(
    session: AsyncSession,
    subscription_id: str,
    function_id: str,
) -> SaasUsage:
    """
    Increment usage counter for a function call.

    Args:
        session: Database session
        subscription_id: Subscription ID
        function_id: Function ID

    Returns:
        Updated or created SaasUsage record
    """
    now = utcnow()

    result = await session.execute(
        select(SaasUsage).where(
            and_(
                SaasUsage.subscription_id == subscription_id,
                SaasUsage.function_id == function_id,
                SaasUsage.period_year == now.year,
                SaasUsage.period_month == now.month,
            )
        )
    )
    usage = result.scalars().first()

    if usage:
        usage.call_count += 1
        usage.last_call_at = now
    else:
        usage = SaasUsage(
            id=new_uuid(),
            subscription_id=subscription_id,
            function_id=function_id,
            period_year=now.year,
            period_month=now.month,
            call_count=1,
            last_call_at=now,
        )
        session.add(usage)

    return usage


async def get_usage_stats(
    session: AsyncSession,
    subscription_id: str,
) -> Dict[str, Dict[str, Any]]:
    """
    Get usage statistics for a subscription.

    Args:
        session: Database session
        subscription_id: Subscription ID

    Returns:
        Dict mapping function_id to {current, limit, percentage}
    """
    now = utcnow()

    # Get all usage records for this month
    result = await session.execute(
        select(SaasUsage).where(
            and_(
                SaasUsage.subscription_id == subscription_id,
                SaasUsage.period_year == now.year,
                SaasUsage.period_month == now.month,
            )
        )
    )
    usage_records = result.scalars().all()

    # Get the subscription to find the plan
    sub_result = await session.execute(
        select(SaasSubscription).where(SaasSubscription.id == subscription_id)
    )
    subscription = sub_result.scalars().first()

    if not subscription:
        return {}

    # Get all limits for this plan
    limits_result = await session.execute(
        select(SaasPlanLimit).where(SaasPlanLimit.plan_id == subscription.plan_id)
    )
    limits = {lim.function_id: lim.max_calls_per_month for lim in limits_result.scalars().all()}

    # Build stats dict
    stats = {}
    for usage in usage_records:
        func_id = usage.function_id
        limit = limits.get(func_id, 100)  # Default 100 if not defined
        current = usage.call_count

        if limit == -1:
            percentage = 0  # Unlimited
        else:
            percentage = (current / limit * 100) if limit > 0 else 100

        stats[func_id] = {
            "current": current,
            "limit": limit,
            "percentage": min(percentage, 100),
            "last_call_at": usage.last_call_at.isoformat() if usage.last_call_at else None,
        }

    return stats


async def get_default_plan(
    session: AsyncSession,
    saas_id: str,
) -> Optional[SaasPlan]:
    """
    Get the default plan for a SaaS product.

    Args:
        session: Database session
        saas_id: SaaS product ID

    Returns:
        Default plan if found, None otherwise
    """
    # First try to find a plan marked as default
    result = await session.execute(
        select(SaasPlan).where(
            and_(
                SaasPlan.saas_id == saas_id,
                SaasPlan.is_default == True,
                SaasPlan.is_active == True,
            )
        )
    )
    plan = result.scalars().first()

    if plan:
        return plan

    # Otherwise, return the first free plan
    result = await session.execute(
        select(SaasPlan).where(
            and_(
                SaasPlan.saas_id == saas_id,
                SaasPlan.price_monthly_cents == 0,
                SaasPlan.is_active == True,
            )
        ).order_by(SaasPlan.display_order)
    )
    return result.scalars().first()


async def ensure_subscription(
    session: AsyncSession,
    user_id: str,
    saas_id: str,
) -> Optional[SaasSubscription]:
    """
    Ensure a user has a subscription to a SaaS, creating a free one if needed.

    Args:
        session: Database session
        user_id: User ID
        saas_id: SaaS product ID

    Returns:
        Existing or newly created subscription, None if no default plan exists
    """
    # Check for existing subscription
    subscription = await get_user_subscription(session, user_id, saas_id)
    if subscription:
        return subscription

    # Get default plan
    default_plan = await get_default_plan(session, saas_id)
    if not default_plan:
        return None

    # Create free subscription
    subscription = await create_subscription(
        session=session,
        user_id=user_id,
        saas_id=saas_id,
        plan_id=default_plan.id,
        status="active",
    )

    return subscription
