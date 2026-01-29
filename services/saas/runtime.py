# services/saas/runtime.py
"""
SaaS runtime route handler.
Serves generated SaaS templates at /s/{slug}
"""
from __future__ import annotations

import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, dep_optional_jwt_user, User
from core.models.saas import SaasProduct, SaasPlan

from services.saas.saas_service import get_saas_by_slug
from services.saas.subscription_service import (
    get_user_subscription,
    ensure_subscription,
    get_usage_stats,
)
from services.saas.gemini_generator import inject_runtime_helpers, inject_user_context

router = APIRouter(tags=["saas-runtime"])


def _get_base_url(request: Request) -> str:
    """Extract the base URL from the request."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.url.netloc)
    return f"{proto}://{host}"


def _get_login_url(request: Request) -> str:
    """Get the OIDC login URL."""
    base = _get_base_url(request)
    api_prefix = os.getenv("API_PREFIX", "").strip("/")
    if api_prefix:
        return f"{base}/{api_prefix}/auth/oidc/start"
    return f"{base}/auth/oidc/start"


@router.get("/s/{slug}", response_class=HTMLResponse)
async def serve_saas(
    slug: str,
    request: Request,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Serve a SaaS application at /s/{slug}.

    If user is not logged in and the SaaS is published, redirect to login
    then return to this URL.

    If logged in, render the template with user context injected.
    """
    # Get the SaaS product
    saas = await get_saas_by_slug(session, slug)

    if not saas:
        raise HTTPException(404, "SaaS not found")

    # Check if published (or if owner is accessing)
    is_owner = current and saas.owner_id == current.id

    if not saas.is_published and not is_owner:
        raise HTTPException(404, "SaaS not found")

    if not saas.template_html:
        if is_owner:
            raise HTTPException(400, "Template not generated yet")
        raise HTTPException(404, "SaaS not found")

    # Build base URLs
    base_url = _get_base_url(request)
    login_url = _get_login_url(request)
    current_url = f"{base_url}/s/{slug}"

    # Check if user needs to login
    if not current:
        # For published SaaS, we allow anonymous viewing
        # but function calls will require login
        pass

    # Get function info for the template
    functions_for_template = []
    for sf in saas.functions:
        functions_for_template.append({
            "id": sf.function_id,
            "alias": sf.alias or sf.function_id,
        })

    # Inject runtime helpers into template
    html = inject_runtime_helpers(
        template_html=saas.template_html,
        saas_id=saas.id,
        saas_name=saas.name,
        functions=functions_for_template,
        api_base_url=base_url,
        login_url=login_url,
    )

    # If user is logged in, inject their context
    if current:
        subscription = await ensure_subscription(session, current.id, saas.id)
        await session.commit()

        if subscription:
            # Get plan name
            plan = await session.get(SaasPlan, subscription.plan_id)
            plan_name = plan.name if plan else None

            # Get usage stats
            usage = await get_usage_stats(session, subscription.id)

            # Build limits dict
            limits = {}
            if plan:
                for limit in plan.limits:
                    limits[limit.function_id] = limit.max_calls_per_month

            # Build current usage dict
            usage_dict = {k: v.get("current", 0) for k, v in usage.items()}

            html = inject_user_context(
                html=html,
                is_logged_in=True,
                user_id=current.id,
                plan_name=plan_name,
                limits=limits,
                usage=usage_dict,
            )
        else:
            html = inject_user_context(
                html=html,
                is_logged_in=True,
                user_id=current.id,
                plan_name=None,
                limits={},
                usage={},
            )
    else:
        html = inject_user_context(
            html=html,
            is_logged_in=False,
            user_id=None,
            plan_name=None,
            limits={},
            usage={},
        )

    return HTMLResponse(content=html)


@router.get("/s/{slug}/login")
async def saas_login_redirect(
    slug: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """
    Redirect to Functory login with callback to the SaaS.
    Used by the SaaS template when user needs to authenticate.
    """
    # Verify SaaS exists
    saas = await get_saas_by_slug(session, slug, include_functions=False, include_plans=False)

    if not saas or not saas.is_published:
        raise HTTPException(404, "SaaS not found")

    base_url = _get_base_url(request)
    login_url = _get_login_url(request)
    callback_url = f"{base_url}/s/{slug}"

    # Redirect to OIDC start with callback
    redirect_url = f"{login_url}?redirect={callback_url}"

    return RedirectResponse(url=redirect_url)


@router.get("/s/{slug}/plans")
async def get_saas_plans(
    slug: str,
    session: AsyncSession = Depends(get_session),
):
    """
    Get available plans for a SaaS product.
    Public endpoint for displaying pricing.
    """
    saas = await get_saas_by_slug(session, slug)

    if not saas or not saas.is_published:
        raise HTTPException(404, "SaaS not found")

    plans = [
        {
            "id": plan.id,
            "name": plan.name,
            "description": plan.description,
            "price_monthly_cents": plan.price_monthly_cents,
            "price_display": f"{plan.price_monthly_cents / 100:.2f} EUR/month" if plan.price_monthly_cents > 0 else "Free",
            "features": plan.features_json or [],
            "is_default": plan.is_default,
        }
        for plan in sorted(saas.plans, key=lambda p: p.display_order)
        if plan.is_active
    ]

    return {
        "saas_id": saas.id,
        "saas_name": saas.name,
        "plans": plans,
    }


@router.get("/s/{slug}/subscription")
async def get_saas_subscription_status(
    slug: str,
    current: User = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get current user's subscription status for a SaaS.
    """
    if not current:
        return {
            "is_subscribed": False,
            "requires_login": True,
        }

    saas = await get_saas_by_slug(session, slug, include_functions=False, include_plans=False)

    if not saas or not saas.is_published:
        raise HTTPException(404, "SaaS not found")

    subscription = await get_user_subscription(session, current.id, saas.id)

    if not subscription:
        return {
            "is_subscribed": False,
            "requires_login": False,
        }

    # Get plan details
    plan = await session.get(SaasPlan, subscription.plan_id)

    # Get usage
    usage = await get_usage_stats(session, subscription.id)

    return {
        "is_subscribed": True,
        "subscription_id": subscription.id,
        "status": subscription.status,
        "plan": {
            "id": plan.id,
            "name": plan.name,
            "price_monthly_cents": plan.price_monthly_cents,
        } if plan else None,
        "current_period_end": subscription.current_period_end.isoformat() if subscription.current_period_end else None,
        "usage": usage,
    }
