# services/saas/saas_service.py
"""
SaaS product management service.
Handles creation, retrieval, update, and deletion of SaaS products.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.config import utcnow
from core.models.base import new_uuid
from core.models.saas import (
    SaasProduct,
    SaasFunction,
    SaasPlan,
    SaasPlanLimit,
)
from core.models.functions import Function, FunctionVersion

from services.saas.gemini_generator import generate_saas_template


def slugify(text: str) -> str:
    """
    Convert text to a URL-safe slug.

    Args:
        text: Text to slugify

    Returns:
        Slugified string
    """
    # Convert to lowercase
    text = text.lower()
    # Replace spaces and underscores with hyphens
    text = re.sub(r'[\s_]+', '-', text)
    # Remove non-alphanumeric characters except hyphens
    text = re.sub(r'[^a-z0-9-]', '', text)
    # Remove multiple consecutive hyphens
    text = re.sub(r'-+', '-', text)
    # Remove leading/trailing hyphens
    text = text.strip('-')
    return text[:100]  # Max length


async def check_slug_available(
    session: AsyncSession,
    slug: str,
    exclude_id: Optional[str] = None,
) -> bool:
    """
    Check if a slug is available.

    Args:
        session: Database session
        slug: Slug to check
        exclude_id: ID to exclude from check (for updates)

    Returns:
        True if slug is available
    """
    query = select(SaasProduct.id).where(SaasProduct.slug == slug)
    if exclude_id:
        query = query.where(SaasProduct.id != exclude_id)
    result = await session.execute(query)
    return result.scalars().first() is None


async def generate_unique_slug(
    session: AsyncSession,
    base_name: str,
    exclude_id: Optional[str] = None,
) -> str:
    """
    Generate a unique slug from a base name.

    Args:
        session: Database session
        base_name: Base name to slugify
        exclude_id: ID to exclude from check

    Returns:
        Unique slug string
    """
    base_slug = slugify(base_name)
    if not base_slug:
        base_slug = "saas"

    slug = base_slug
    counter = 1

    while not await check_slug_available(session, slug, exclude_id):
        slug = f"{base_slug}-{counter}"
        counter += 1
        if counter > 1000:
            # Safety valve
            slug = f"{base_slug}-{new_uuid()[:8]}"
            break

    return slug


async def get_function_info(
    session: AsyncSession,
    function_id: str,
) -> Optional[Dict[str, Any]]:
    """
    Get function information for template generation.

    Args:
        session: Database session
        function_id: Function ID

    Returns:
        Function info dict or None
    """
    func = await session.get(Function, function_id)
    if not func:
        return None

    # Get latest version
    result = await session.execute(
        select(FunctionVersion)
        .where(FunctionVersion.function_id == function_id)
        .order_by(FunctionVersion.created_at.desc())
        .limit(1)
    )
    version = result.scalars().first()

    manifest = version.manifest if version else {}

    return {
        "id": func.id,
        "name": func.name,
        "namespace": func.namespace,
        "description": func.description or "",
        "inputs": manifest.get("inputs", {}),
        "outputs": manifest.get("outputs", {}),
    }


async def create_saas_product(
    session: AsyncSession,
    owner_id: str,
    name: str,
    description: str,
    function_ids: List[str],
    branding: Dict[str, Any],
    gemini_prompt: str,
    plans: List[Dict[str, Any]],
    generate_template: bool = True,
) -> SaasProduct:
    """
    Create a new SaaS product.

    Args:
        session: Database session
        owner_id: Owner user ID
        name: SaaS name
        description: SaaS description
        function_ids: List of function IDs to include
        branding: Branding configuration
        gemini_prompt: Custom prompt for template generation
        plans: List of plan configurations
        generate_template: Whether to generate template via Gemini

    Returns:
        Created SaasProduct

    Raises:
        ValueError: If validation fails
    """
    # Validate owner owns all functions
    for func_id in function_ids:
        func = await session.get(Function, func_id)
        if not func:
            raise ValueError(f"Function {func_id} not found")
        # Check ownership via created_by
        if func.created_by != owner_id:
            raise ValueError(f"You don't own function {func_id}")

    # Generate unique slug
    slug = await generate_unique_slug(session, name)

    # Create the SaaS product
    saas = SaasProduct(
        id=new_uuid(),
        owner_id=owner_id,
        slug=slug,
        name=name,
        description=description,
        branding_json=branding or {},
        gemini_prompt=gemini_prompt,
        is_published=False,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    session.add(saas)
    await session.flush()

    # Create function mappings
    functions_info = []
    for idx, func_id in enumerate(function_ids):
        func_info = await get_function_info(session, func_id)
        if func_info:
            functions_info.append(func_info)

            saas_func = SaasFunction(
                id=new_uuid(),
                saas_id=saas.id,
                function_id=func_id,
                alias=func_info["name"],  # Use function name as alias
                is_dynamic=False,
                display_order=idx,
                created_at=utcnow(),
            )
            session.add(saas_func)

    await session.flush()

    # Create plans
    plans_info = []
    created_plans = []
    for idx, plan_config in enumerate(plans):
        plan = SaasPlan(
            id=new_uuid(),
            saas_id=saas.id,
            name=plan_config.get("name", f"Plan {idx + 1}"),
            description=plan_config.get("description", ""),
            price_monthly_cents=plan_config.get("price_monthly_cents", 0),
            is_default=plan_config.get("is_default", idx == 0),
            is_active=True,
            display_order=idx,
            features_json=plan_config.get("features", []),
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        session.add(plan)
        await session.flush()
        created_plans.append(plan)

        plans_info.append({
            "name": plan.name,
            "description": plan.description,
            "price_monthly_cents": plan.price_monthly_cents,
            "features": plan.features_json,
        })

        # Create limits for this plan
        limits = plan_config.get("limits", {})
        for func_id, max_calls in limits.items():
            limit = SaasPlanLimit(
                id=new_uuid(),
                plan_id=plan.id,
                function_id=func_id,
                max_calls_per_month=max_calls,
                created_at=utcnow(),
            )
            session.add(limit)

    # Generate template via Gemini if requested
    if generate_template and functions_info:
        try:
            template_html = await generate_saas_template(
                saas_name=name,
                description=description,
                branding=branding,
                functions=functions_info,
                plans=plans_info,
                gemini_prompt=gemini_prompt,
            )
            saas.template_html = template_html
        except Exception as e:
            # Log error but don't fail the creation
            print(f"[saas] Template generation failed: {e}")
            saas.template_html = None

    return saas


async def get_saas_by_slug(
    session: AsyncSession,
    slug: str,
    include_functions: bool = True,
    include_plans: bool = True,
) -> Optional[SaasProduct]:
    """
    Get a SaaS product by slug.

    Args:
        session: Database session
        slug: SaaS slug
        include_functions: Whether to eagerly load functions
        include_plans: Whether to eagerly load plans

    Returns:
        SaasProduct if found, None otherwise
    """
    query = select(SaasProduct).where(SaasProduct.slug == slug)

    if include_functions:
        query = query.options(selectinload(SaasProduct.functions))
    if include_plans:
        query = query.options(selectinload(SaasProduct.plans))

    result = await session.execute(query)
    return result.scalars().first()


async def get_saas_by_id(
    session: AsyncSession,
    saas_id: str,
    include_functions: bool = True,
    include_plans: bool = True,
) -> Optional[SaasProduct]:
    """
    Get a SaaS product by ID.

    Args:
        session: Database session
        saas_id: SaaS ID
        include_functions: Whether to eagerly load functions
        include_plans: Whether to eagerly load plans

    Returns:
        SaasProduct if found, None otherwise
    """
    query = select(SaasProduct).where(SaasProduct.id == saas_id)

    if include_functions:
        query = query.options(selectinload(SaasProduct.functions))
    if include_plans:
        query = query.options(selectinload(SaasProduct.plans))

    result = await session.execute(query)
    return result.scalars().first()


async def get_user_saas_products(
    session: AsyncSession,
    owner_id: str,
    include_functions: bool = True,
    include_plans: bool = True,
) -> List[SaasProduct]:
    """
    Get all SaaS products owned by a user.

    Args:
        session: Database session
        owner_id: Owner user ID
        include_functions: Whether to eagerly load functions
        include_plans: Whether to eagerly load plans

    Returns:
        List of SaasProduct
    """
    query = select(SaasProduct).where(SaasProduct.owner_id == owner_id)

    if include_functions:
        query = query.options(selectinload(SaasProduct.functions))
    if include_plans:
        query = query.options(selectinload(SaasProduct.plans))

    query = query.order_by(SaasProduct.created_at.desc())

    result = await session.execute(query)
    return list(result.scalars().all())


async def update_saas_product(
    session: AsyncSession,
    saas_id: str,
    owner_id: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    branding: Optional[Dict[str, Any]] = None,
    gemini_prompt: Optional[str] = None,
    is_published: Optional[bool] = None,
) -> Optional[SaasProduct]:
    """
    Update a SaaS product.

    Args:
        session: Database session
        saas_id: SaaS ID to update
        owner_id: Owner ID (for authorization)
        name: New name (optional)
        description: New description (optional)
        branding: New branding config (optional)
        gemini_prompt: New Gemini prompt (optional)
        is_published: New publish status (optional)

    Returns:
        Updated SaasProduct if found and authorized, None otherwise
    """
    saas = await get_saas_by_id(session, saas_id, include_functions=False, include_plans=False)

    if not saas or saas.owner_id != owner_id:
        return None

    if name is not None:
        saas.name = name
        # Update slug if name changed
        saas.slug = await generate_unique_slug(session, name, exclude_id=saas_id)

    if description is not None:
        saas.description = description

    if branding is not None:
        saas.branding_json = branding

    if gemini_prompt is not None:
        saas.gemini_prompt = gemini_prompt

    if is_published is not None:
        saas.is_published = is_published

    saas.updated_at = utcnow()

    return saas


async def delete_saas_product(
    session: AsyncSession,
    saas_id: str,
    owner_id: str,
) -> bool:
    """
    Delete a SaaS product.

    Args:
        session: Database session
        saas_id: SaaS ID to delete
        owner_id: Owner ID (for authorization)

    Returns:
        True if deleted, False if not found or not authorized
    """
    saas = await get_saas_by_id(session, saas_id, include_functions=False, include_plans=False)

    if not saas or saas.owner_id != owner_id:
        return False

    await session.delete(saas)
    return True


async def regenerate_template(
    session: AsyncSession,
    saas_id: str,
    owner_id: str,
) -> Optional[str]:
    """
    Regenerate the template for a SaaS product.

    Args:
        session: Database session
        saas_id: SaaS ID
        owner_id: Owner ID (for authorization)

    Returns:
        New template HTML if successful, None if failed or unauthorized
    """
    saas = await get_saas_by_id(session, saas_id, include_functions=True, include_plans=True)

    if not saas or saas.owner_id != owner_id:
        return None

    # Get function info
    functions_info = []
    for saas_func in saas.functions:
        func_info = await get_function_info(session, saas_func.function_id)
        if func_info:
            func_info["alias"] = saas_func.alias
            functions_info.append(func_info)

    # Get plans info
    plans_info = [
        {
            "name": plan.name,
            "description": plan.description,
            "price_monthly_cents": plan.price_monthly_cents,
            "features": plan.features_json,
        }
        for plan in saas.plans
    ]

    # Generate new template
    try:
        template_html = await generate_saas_template(
            saas_name=saas.name,
            description=saas.description or "",
            branding=saas.branding_json,
            functions=functions_info,
            plans=plans_info,
            gemini_prompt=saas.gemini_prompt or "",
        )
        saas.template_html = template_html
        saas.updated_at = utcnow()
        return template_html
    except Exception as e:
        print(f"[saas] Template regeneration failed: {e}")
        return None
