# services/saas/api.py
"""
SaaS API endpoints.
- POST /api/saas/create - Create a new SaaS product
- GET /api/saas - List user's SaaS products
- GET /api/saas/{id} - Get SaaS details
- PATCH /api/saas/{id} - Update SaaS product
- DELETE /api/saas/{id} - Delete SaaS product
- POST /api/saas/{id}/regenerate - Regenerate template
- POST /api/saas/{id}/publish - Publish/unpublish
- POST /api/saas/{saas_id}/call/{function_id} - Call a function
- Stripe integration endpoints

NOTE: This is a BETA feature. Only users with ui.is_beta_tester=true can access
the creation/management endpoints. The runtime endpoint /s/{slug} is accessible
to all authenticated users.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, dep_jwt_user, dep_optional_jwt_user, User, UserProfile
from core.models.saas import (
    SaasProduct,
    SaasFunction,
    SaasPlan,
    SaasPlanLimit,
)

from services.saas.saas_service import (
    create_saas_product,
    get_saas_by_id,
    get_saas_by_slug,
    get_user_saas_products,
    update_saas_product,
    delete_saas_product,
    regenerate_template,
    get_function_info,
)
from services.saas.subscription_service import (
    get_user_subscription,
    ensure_subscription,
    check_usage_limit,
    increment_usage,
    get_usage_stats,
)

router = APIRouter(prefix="/api/saas", tags=["saas"])


# ======================== Beta Tester Dependency ========================


async def dep_beta_tester(
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
) -> User:
    """
    Dependency that ensures the user is a beta tester.
    Raises 403 if the user doesn't have ui.is_beta_tester=true in their settings.
    """
    # Get user profile with settings
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current.id)
    )
    profile = result.scalars().first()

    # Check beta tester setting
    settings = profile.settings if profile else {}
    is_beta_tester = settings.get("ui.is_beta_tester", False)

    if not is_beta_tester:
        raise HTTPException(
            status_code=403,
            detail="This feature is in beta. Enable beta testing in your settings to access it."
        )

    return current


# ======================== Pydantic Schemas ========================


class PlanLimitIn(BaseModel):
    function_id: str
    max_calls_per_month: int = Field(ge=-1, default=100)


class PlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = None
    price_monthly_cents: int = Field(ge=0, default=0)
    is_default: bool = False
    features: List[str] = Field(default_factory=list)
    limits: Dict[str, int] = Field(default_factory=dict)


class SaasCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    function_ids: List[str] = Field(min_length=1)
    branding: Dict[str, Any] = Field(default_factory=dict)
    gemini_prompt: str = Field(default="")
    plans: List[PlanIn] = Field(default_factory=list)


class SaasUpdateIn(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    branding: Optional[Dict[str, Any]] = None
    gemini_prompt: Optional[str] = None
    is_published: Optional[bool] = None


class FunctionCallIn(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


class SaasFunctionOut(BaseModel):
    id: str
    function_id: str
    alias: Optional[str]
    is_dynamic: bool
    display_order: int


class SaasPlanOut(BaseModel):
    id: str
    name: str
    description: Optional[str]
    price_monthly_cents: int
    is_default: bool
    is_active: bool
    display_order: int
    features: List[str]


class SaasOut(BaseModel):
    id: str
    slug: str
    name: str
    description: Optional[str]
    branding: Dict[str, Any]
    gemini_prompt: Optional[str]
    is_published: bool
    has_template: bool
    created_at: str
    updated_at: str
    functions: Optional[List[SaasFunctionOut]] = None
    plans: Optional[List[SaasPlanOut]] = None


class SaasListOut(BaseModel):
    items: List[SaasOut]
    total: int


# ======================== Helper Functions ========================


def saas_to_out(saas: SaasProduct, include_relations: bool = True) -> SaasOut:
    """Convert SaasProduct model to output schema."""
    result = SaasOut(
        id=saas.id,
        slug=saas.slug,
        name=saas.name,
        description=saas.description,
        branding=saas.branding_json or {},
        gemini_prompt=saas.gemini_prompt,
        is_published=saas.is_published,
        has_template=bool(saas.template_html),
        created_at=saas.created_at.isoformat(),
        updated_at=saas.updated_at.isoformat(),
    )

    if include_relations and hasattr(saas, 'functions') and saas.functions:
        result.functions = [
            SaasFunctionOut(
                id=f.id,
                function_id=f.function_id,
                alias=f.alias,
                is_dynamic=f.is_dynamic,
                display_order=f.display_order,
            )
            for f in sorted(saas.functions, key=lambda x: x.display_order)
        ]

    if include_relations and hasattr(saas, 'plans') and saas.plans:
        result.plans = [
            SaasPlanOut(
                id=p.id,
                name=p.name,
                description=p.description,
                price_monthly_cents=p.price_monthly_cents,
                is_default=p.is_default,
                is_active=p.is_active,
                display_order=p.display_order,
                features=p.features_json or [],
            )
            for p in sorted(saas.plans, key=lambda x: x.display_order)
        ]

    return result


# ======================== Endpoints ========================


@router.post("/create", response_model=SaasOut)
async def create_saas(
    body: SaasCreateIn,
    current: User = Depends(dep_beta_tester),
    session: AsyncSession = Depends(get_session),
):
    """
    Create a new SaaS product.

    The template will be generated via Gemini API.
    """
    # Ensure at least one plan is provided (or create a default free plan)
    plans = body.plans
    if not plans:
        plans = [
            PlanIn(
                name="Free",
                description="Basic access",
                price_monthly_cents=0,
                is_default=True,
                features=["Basic access to all features"],
                limits={fid: 100 for fid in body.function_ids},
            )
        ]

    try:
        saas = await create_saas_product(
            session=session,
            owner_id=current.id,
            name=body.name,
            description=body.description or "",
            function_ids=body.function_ids,
            branding=body.branding,
            gemini_prompt=body.gemini_prompt,
            plans=[p.model_dump() for p in plans],
            generate_template=True,
        )
        await session.commit()

        # Reload with relations
        saas = await get_saas_by_id(session, saas.id)
        return saas_to_out(saas)

    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("", response_model=SaasListOut)
async def list_my_saas(
    current: User = Depends(dep_beta_tester),
    session: AsyncSession = Depends(get_session),
):
    """
    List all SaaS products owned by the current user.
    """
    products = await get_user_saas_products(session, current.id)
    return SaasListOut(
        items=[saas_to_out(p) for p in products],
        total=len(products),
    )


@router.get("/{saas_id}", response_model=SaasOut)
async def get_saas(
    saas_id: str,
    current: User = Depends(dep_beta_tester),
    session: AsyncSession = Depends(get_session),
):
    """
    Get a SaaS product by ID.
    Only accessible by the owner.
    """
    saas = await get_saas_by_id(session, saas_id)

    if not saas:
        raise HTTPException(404, "SaaS product not found")

    if saas.owner_id != current.id:
        raise HTTPException(403, "Access denied")

    return saas_to_out(saas)


@router.patch("/{saas_id}", response_model=SaasOut)
async def update_saas(
    saas_id: str,
    body: SaasUpdateIn,
    current: User = Depends(dep_beta_tester),
    session: AsyncSession = Depends(get_session),
):
    """
    Update a SaaS product.
    Only accessible by the owner.
    """
    saas = await update_saas_product(
        session=session,
        saas_id=saas_id,
        owner_id=current.id,
        name=body.name,
        description=body.description,
        branding=body.branding,
        gemini_prompt=body.gemini_prompt,
        is_published=body.is_published,
    )

    if not saas:
        raise HTTPException(404, "SaaS product not found or access denied")

    await session.commit()

    # Reload with relations
    saas = await get_saas_by_id(session, saas_id)
    return saas_to_out(saas)


@router.delete("/{saas_id}")
async def delete_saas(
    saas_id: str,
    current: User = Depends(dep_beta_tester),
    session: AsyncSession = Depends(get_session),
):
    """
    Delete a SaaS product.
    Only accessible by the owner.
    """
    success = await delete_saas_product(session, saas_id, current.id)

    if not success:
        raise HTTPException(404, "SaaS product not found or access denied")

    await session.commit()
    return {"status": "deleted"}


@router.post("/{saas_id}/regenerate")
async def regenerate_saas_template(
    saas_id: str,
    current: User = Depends(dep_beta_tester),
    session: AsyncSession = Depends(get_session),
):
    """
    Regenerate the HTML template for a SaaS product.
    """
    template = await regenerate_template(session, saas_id, current.id)

    if template is None:
        raise HTTPException(400, "Template regeneration failed or access denied")

    await session.commit()
    return {"status": "regenerated", "has_template": True}


@router.post("/{saas_id}/publish")
async def publish_saas(
    saas_id: str,
    publish: bool = True,
    current: User = Depends(dep_beta_tester),
    session: AsyncSession = Depends(get_session),
):
    """
    Publish or unpublish a SaaS product.
    """
    saas = await get_saas_by_id(session, saas_id, include_functions=False, include_plans=False)

    if not saas or saas.owner_id != current.id:
        raise HTTPException(404, "SaaS product not found or access denied")

    if publish and not saas.template_html:
        raise HTTPException(400, "Cannot publish without a generated template")

    saas.is_published = publish
    await session.commit()

    return {"status": "published" if publish else "unpublished", "is_published": publish}


# ======================== Function Execution ========================


@router.post("/{saas_id}/call/{function_id}")
async def call_saas_function(
    saas_id: str,
    function_id: str,
    body: FunctionCallIn,
    request: Request,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Call a function through the SaaS gateway.

    Checks:
    - User is authenticated
    - User has a subscription to this SaaS
    - Subscription is active
    - Function is part of this SaaS
    - User has remaining quota for this function
    """
    # Check authentication
    if not current:
        raise HTTPException(401, "Authentication required")

    # Get the SaaS product
    saas = await get_saas_by_id(session, saas_id)
    if not saas:
        raise HTTPException(404, "SaaS product not found")

    if not saas.is_published:
        # Only owner can call unpublished SaaS
        if saas.owner_id != current.id:
            raise HTTPException(404, "SaaS product not found")

    # Find the function in this SaaS
    saas_func = None
    for sf in saas.functions:
        if sf.alias == function_id or sf.function_id == function_id:
            saas_func = sf
            break

    if not saas_func:
        raise HTTPException(404, "Function not found in this SaaS")

    # Get or create subscription
    subscription = await ensure_subscription(session, current.id, saas_id)
    if not subscription:
        raise HTTPException(403, "No plan available for this SaaS")

    # Check subscription status
    if subscription.status not in ("active", "trialing"):
        raise HTTPException(403, "Subscription is not active")

    # Check usage limit
    allowed, current_usage, limit = await check_usage_limit(
        session, subscription, saas_func.function_id
    )

    if not allowed:
        raise HTTPException(
            403,
            f"Monthly quota exceeded for this function ({current_usage}/{limit} calls used)"
        )

    # Forward the call to the actual function executor via internal API
    # We use the gateway_api's local_submit handler
    try:
        from apis.gateway.routes.submit import local_submit
        from core import create_browser_api_key, get_active_browser_key

        # Get or create an API key for the user to execute
        browser_key = await get_active_browser_key(session, user_id=current.id)
        if not browser_key:
            _, _ = await create_browser_api_key(session, tenant_id=current.tenant_id, user_id=current.id)
            await session.flush()
            browser_key = await get_active_browser_key(session, user_id=current.id)

        if not browser_key:
            raise HTTPException(500, "Failed to create execution context")

        # Build the submit payload
        submit_body = {
            "only_main": True,
            "main_args": [],
            "main_kwargs": body.inputs or {},
            "function_id": saas_func.function_id,
        }

        # Call the gateway submit handler
        result = await local_submit(
            body=submit_body,
            stream=False,
            editor_pid_qs=None,
            x_api_key=None,
            authorization=None,
            key_auth=browser_key,
            session=session,
            request=request,
        )

        # Increment usage on success
        await increment_usage(session, subscription.id, saas_func.function_id)
        await session.commit()

        # Handle different response types
        if hasattr(result, 'body'):
            # It's a Response object
            import json as json_mod
            content = result.body
            if isinstance(content, bytes):
                content = content.decode('utf-8')
            return json_mod.loads(content) if content else {}

        return result

    except HTTPException:
        raise
    except ImportError:
        # Fallback: call the function via HTTP internally
        raise HTTPException(501, "Function execution not available in this configuration")
    except Exception as e:
        print(f"[saas] Function execution error: {e}")
        raise HTTPException(500, f"Function execution failed: {str(e)}")


@router.get("/{saas_id}/usage")
async def get_saas_usage(
    saas_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get current usage statistics for a user's SaaS subscription.
    """
    subscription = await get_user_subscription(session, current.id, saas_id)

    if not subscription:
        raise HTTPException(404, "No subscription found")

    stats = await get_usage_stats(session, subscription.id)

    return {
        "subscription_id": subscription.id,
        "plan_id": subscription.plan_id,
        "status": subscription.status,
        "usage": stats,
    }
