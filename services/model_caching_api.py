# services/model_caching_api.py
"""
API endpoints for Model Caching feature.
Allows users to enable/disable model caching for their editor projects.

Pricing:
- First 1 GB free per user
- $0.20/GB/month after that

Security:
- All endpoints require JWT authentication
- Users can only access their own caching settings
- Tenant isolation enforced
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from core import (
    get_session,
    dep_jwt_user,
    User,
    utcnow,
)
from core.models import ModelCachingSettings, ModelCachingUsage

# Pricing constants
FREE_TIER_GB = Decimal("1.0")
PRICE_PER_GB_MONTH = Decimal("0.20")


router = APIRouter(prefix="/me/model-caching", tags=["model-caching"])


# ============================================================================
# Pydantic Models
# ============================================================================

class ModelCachingSettingsOut(BaseModel):
    """Response model for caching settings."""
    id: str
    project_id: str
    enabled: bool
    status: str  # inactive | pending | active | error
    status_message: Optional[str] = None
    detected_models: List[str] = []
    estimated_size_gb: float = 0.0
    modal_volume_name: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    enabled_at: Optional[str] = None
    disabled_at: Optional[str] = None

    model_config = {"from_attributes": True}


class ModelCachingEnableIn(BaseModel):
    """Request model to enable caching."""
    project_id: str = Field(..., description="Editor project ID")
    detected_models: List[str] = Field(default=[], description="List of detected model names/paths")
    estimated_size_gb: float = Field(default=0.0, ge=0.0, description="Estimated total size in GB")


class ModelCachingEnableOut(BaseModel):
    """Response after enabling caching."""
    success: bool
    settings: ModelCachingSettingsOut
    pricing: Dict[str, Any]
    message: str


class ModelCachingDisableOut(BaseModel):
    """Response after disabling caching."""
    success: bool
    settings: ModelCachingSettingsOut
    message: str


class ModelCachingStatusOut(BaseModel):
    """Status response."""
    project_id: str
    enabled: bool
    status: str
    status_message: Optional[str] = None
    detected_models: List[str] = []
    estimated_size_gb: float = 0.0
    pricing: Dict[str, Any]


class ModelCachingUsageOut(BaseModel):
    """Usage response for a billing period."""
    billing_month: str
    total_gb_cached: float
    billable_gb: float
    cost_usd: float
    is_billed: bool


class ModelCachingUsageSummaryOut(BaseModel):
    """Summary of all caching usage for a user."""
    total_projects_with_caching: int
    total_gb_cached: float
    total_billable_gb: float
    free_tier_remaining_gb: float
    estimated_monthly_cost: float
    usage_by_month: List[ModelCachingUsageOut]


class PricingInfoOut(BaseModel):
    """Pricing calculation response."""
    total_size_gb: float
    free_tier_gb: float = 1.0
    billable_gb: float
    price_per_gb_month: float = 0.20
    monthly_cost: float
    is_free: bool


# ============================================================================
# Helpers
# ============================================================================

def calculate_pricing(size_gb: float) -> Dict[str, Any]:
    """Calculate pricing for a given size."""
    size = Decimal(str(size_gb))
    billable = max(Decimal("0"), size - FREE_TIER_GB)
    monthly_cost = billable * PRICE_PER_GB_MONTH

    return {
        "total_size_gb": float(size),
        "free_tier_gb": float(FREE_TIER_GB),
        "billable_gb": float(billable),
        "price_per_gb_month": float(PRICE_PER_GB_MONTH),
        "monthly_cost": float(monthly_cost),
        "is_free": billable == 0,
    }


def settings_to_dict(s: ModelCachingSettings) -> Dict[str, Any]:
    """Convert ModelCachingSettings to response dict."""
    return {
        "id": s.id,
        "project_id": s.project_id,
        "enabled": s.enabled,
        "status": s.status,
        "status_message": s.status_message,
        "detected_models": list(s.detected_models or []),
        "estimated_size_gb": float(s.estimated_size_gb or 0),
        "modal_volume_name": s.modal_volume_name,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        "enabled_at": s.enabled_at.isoformat() if s.enabled_at else None,
        "disabled_at": s.disabled_at.isoformat() if s.disabled_at else None,
    }


def get_billing_month_start(dt: Optional[datetime] = None) -> datetime:
    """Get the first day of the current month in UTC."""
    if dt is None:
        dt = utcnow()
    return datetime(dt.year, dt.month, 1, tzinfo=timezone.utc)


# ============================================================================
# Modal Volume Management (Background Tasks)
# ============================================================================

async def create_modal_volume_task(settings_id: str, project_id: str, user_id: str):
    """
    Background task to create a Modal volume for caching.
    This will be called after enabling caching.

    TODO: Implement actual Modal SDK calls when ready.
    For now, we simulate the process.
    """
    import asyncio
    from core.database import SessionLocal

    try:
        # Simulate volume creation delay
        await asyncio.sleep(2)

        # Generate volume name
        volume_name = f"functory-cache-{user_id[:8]}-{project_id[:8]}"

        # TODO: Actual Modal SDK call
        # import modal
        # volume = modal.Volume.from_name(volume_name, create_if_missing=True)
        # volume_id = volume.object_id

        # For now, simulate success
        volume_id = f"vol_{project_id[:16]}"

        # Update settings in database
        async with SessionLocal() as session:
            settings = await session.get(ModelCachingSettings, settings_id)
            if settings:
                settings.modal_volume_name = volume_name
                settings.modal_volume_id = volume_id
                settings.status = "active"
                settings.status_message = "Modal volume created and ready"
                settings.updated_at = utcnow()
                await session.commit()

        print(f"[ModelCaching] Volume created: {volume_name} for project {project_id}")

    except Exception as e:
        print(f"[ModelCaching] Error creating volume: {e}")
        # Update status to error
        async with SessionLocal() as session:
            settings = await session.get(ModelCachingSettings, settings_id)
            if settings:
                settings.status = "error"
                settings.status_message = f"Failed to create volume: {str(e)}"
                settings.updated_at = utcnow()
                await session.commit()


async def delete_modal_volume_task(volume_name: str, volume_id: str):
    """
    Background task to delete a Modal volume.
    Called when disabling caching.

    TODO: Implement actual Modal SDK calls when ready.
    """
    try:
        # TODO: Actual Modal SDK call to delete volume
        # import modal
        # volume = modal.Volume.lookup(volume_name)
        # volume.delete()

        print(f"[ModelCaching] Volume deleted: {volume_name}")

    except Exception as e:
        print(f"[ModelCaching] Error deleting volume: {e}")


# ============================================================================
# API Routes
# ============================================================================

@router.post(
    "/enable",
    summary="Enable model caching for a project",
    response_model=ModelCachingEnableOut,
)
async def enable_model_caching(
    body: ModelCachingEnableIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Enable model caching for an editor project.

    This will:
    1. Create or update caching settings
    2. Schedule Modal volume creation (background)
    3. Return pricing information

    Requires JWT authentication. User can only enable caching for their own projects.
    """
    project_id = body.project_id.strip()
    if not project_id:
        raise HTTPException(400, "project_id is required")

    # Check if settings already exist for this user+project
    existing = (await session.execute(
        select(ModelCachingSettings).where(
            and_(
                ModelCachingSettings.user_id == user.id,
                ModelCachingSettings.project_id == project_id,
            )
        )
    )).scalars().first()

    now = utcnow()

    if existing:
        # Update existing settings
        existing.enabled = True
        existing.status = "pending"
        existing.status_message = "Activating model caching..."
        existing.detected_models = body.detected_models
        existing.estimated_size_gb = Decimal(str(body.estimated_size_gb))
        existing.enabled_at = now
        existing.updated_at = now
        existing.disabled_at = None
        settings = existing
    else:
        # Create new settings
        settings = ModelCachingSettings(
            tenant_id=user.tenant_id,
            user_id=user.id,
            project_id=project_id,
            enabled=True,
            status="pending",
            status_message="Activating model caching...",
            detected_models=body.detected_models,
            estimated_size_gb=Decimal(str(body.estimated_size_gb)),
            enabled_at=now,
            created_at=now,
            updated_at=now,
        )
        session.add(settings)

    await session.commit()
    await session.refresh(settings)

    # Schedule background task to create Modal volume
    background_tasks.add_task(
        create_modal_volume_task,
        settings.id,
        project_id,
        user.id,
    )

    # Calculate pricing
    pricing = calculate_pricing(body.estimated_size_gb)

    return ModelCachingEnableOut(
        success=True,
        settings=ModelCachingSettingsOut(**settings_to_dict(settings)),
        pricing=pricing,
        message="Model caching enabled. Volume creation in progress.",
    )


@router.post(
    "/disable",
    summary="Disable model caching for a project",
    response_model=ModelCachingDisableOut,
)
async def disable_model_caching(
    project_id: str = Query(..., description="Editor project ID"),
    background_tasks: BackgroundTasks = None,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Disable model caching for a project.

    This will:
    1. Mark caching as disabled
    2. Optionally delete the Modal volume (background)

    Requires JWT authentication. User can only disable their own caching.
    """
    # Find settings
    settings = (await session.execute(
        select(ModelCachingSettings).where(
            and_(
                ModelCachingSettings.user_id == user.id,
                ModelCachingSettings.project_id == project_id,
            )
        )
    )).scalars().first()

    if not settings:
        raise HTTPException(404, "Model caching settings not found for this project")

    # Check ownership (double-check tenant)
    if settings.tenant_id != user.tenant_id:
        raise HTTPException(403, "Access denied")

    now = utcnow()

    # Update settings
    settings.enabled = False
    settings.status = "inactive"
    settings.status_message = "Model caching disabled"
    settings.disabled_at = now
    settings.updated_at = now

    # Schedule volume deletion if exists
    if background_tasks and settings.modal_volume_name:
        background_tasks.add_task(
            delete_modal_volume_task,
            settings.modal_volume_name,
            settings.modal_volume_id,
        )

    await session.commit()
    await session.refresh(settings)

    return ModelCachingDisableOut(
        success=True,
        settings=ModelCachingSettingsOut(**settings_to_dict(settings)),
        message="Model caching disabled.",
    )


@router.get(
    "/status",
    summary="Get caching status for a project",
    response_model=ModelCachingStatusOut,
)
async def get_model_caching_status(
    project_id: str = Query(..., description="Editor project ID"),
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get the current caching status for a project.

    Requires JWT authentication. Returns 404 if no settings exist.
    """
    settings = (await session.execute(
        select(ModelCachingSettings).where(
            and_(
                ModelCachingSettings.user_id == user.id,
                ModelCachingSettings.project_id == project_id,
            )
        )
    )).scalars().first()

    if not settings:
        # Return default status
        return ModelCachingStatusOut(
            project_id=project_id,
            enabled=False,
            status="inactive",
            status_message=None,
            detected_models=[],
            estimated_size_gb=0.0,
            pricing=calculate_pricing(0.0),
        )

    # Check ownership
    if settings.tenant_id != user.tenant_id:
        raise HTTPException(403, "Access denied")

    return ModelCachingStatusOut(
        project_id=project_id,
        enabled=settings.enabled,
        status=settings.status,
        status_message=settings.status_message,
        detected_models=list(settings.detected_models or []),
        estimated_size_gb=float(settings.estimated_size_gb or 0),
        pricing=calculate_pricing(float(settings.estimated_size_gb or 0)),
    )


@router.get(
    "/settings/{project_id}",
    summary="Get full caching settings for a project",
    response_model=ModelCachingSettingsOut,
)
async def get_model_caching_settings(
    project_id: str,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get the full caching settings for a project.

    Requires JWT authentication.
    """
    settings = (await session.execute(
        select(ModelCachingSettings).where(
            and_(
                ModelCachingSettings.user_id == user.id,
                ModelCachingSettings.project_id == project_id,
            )
        )
    )).scalars().first()

    if not settings:
        raise HTTPException(404, "Model caching settings not found for this project")

    if settings.tenant_id != user.tenant_id:
        raise HTTPException(403, "Access denied")

    return ModelCachingSettingsOut(**settings_to_dict(settings))


@router.get(
    "/list",
    summary="List all caching settings for the user",
    response_model=List[ModelCachingSettingsOut],
)
async def list_model_caching_settings(
    enabled_only: bool = Query(False, description="Only return enabled caching"),
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    List all model caching settings for the authenticated user.
    """
    query = select(ModelCachingSettings).where(
        and_(
            ModelCachingSettings.user_id == user.id,
            ModelCachingSettings.tenant_id == user.tenant_id,
        )
    )

    if enabled_only:
        query = query.where(ModelCachingSettings.enabled == True)

    query = query.order_by(ModelCachingSettings.updated_at.desc())

    settings_list = (await session.execute(query)).scalars().all()

    return [ModelCachingSettingsOut(**settings_to_dict(s)) for s in settings_list]


@router.get(
    "/usage",
    summary="Get caching usage summary",
    response_model=ModelCachingUsageSummaryOut,
)
async def get_model_caching_usage(
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get the model caching usage summary for the authenticated user.
    Shows total usage, billing info, and free tier remaining.
    """
    # Get all enabled caching settings for user
    settings_list = (await session.execute(
        select(ModelCachingSettings).where(
            and_(
                ModelCachingSettings.user_id == user.id,
                ModelCachingSettings.tenant_id == user.tenant_id,
                ModelCachingSettings.enabled == True,
            )
        )
    )).scalars().all()

    # Calculate totals
    total_gb = sum(float(s.estimated_size_gb or 0) for s in settings_list)
    billable_gb = max(0, total_gb - float(FREE_TIER_GB))
    free_remaining = max(0, float(FREE_TIER_GB) - total_gb)
    monthly_cost = billable_gb * float(PRICE_PER_GB_MONTH)

    # Get usage history
    usage_records = (await session.execute(
        select(ModelCachingUsage).where(
            and_(
                ModelCachingUsage.user_id == user.id,
                ModelCachingUsage.tenant_id == user.tenant_id,
            )
        ).order_by(ModelCachingUsage.billing_month.desc())
        .limit(12)  # Last 12 months
    )).scalars().all()

    usage_by_month = [
        ModelCachingUsageOut(
            billing_month=u.billing_month.isoformat() if u.billing_month else "",
            total_gb_cached=float(u.total_gb_cached or 0),
            billable_gb=float(u.billable_gb or 0),
            cost_usd=float(u.cost_usd or 0),
            is_billed=u.is_billed,
        )
        for u in usage_records
    ]

    return ModelCachingUsageSummaryOut(
        total_projects_with_caching=len(settings_list),
        total_gb_cached=total_gb,
        total_billable_gb=billable_gb,
        free_tier_remaining_gb=free_remaining,
        estimated_monthly_cost=monthly_cost,
        usage_by_month=usage_by_month,
    )


@router.get(
    "/pricing",
    summary="Calculate pricing for a given size",
    response_model=PricingInfoOut,
)
async def get_pricing_info(
    size_gb: float = Query(0.0, ge=0.0, description="Size in GB"),
):
    """
    Calculate pricing for a given model size.
    This endpoint is public (no auth required) for UX purposes.
    """
    pricing = calculate_pricing(size_gb)
    return PricingInfoOut(**pricing)


@router.put(
    "/update",
    summary="Update caching settings",
    response_model=ModelCachingSettingsOut,
)
async def update_model_caching_settings(
    project_id: str = Query(..., description="Editor project ID"),
    detected_models: Optional[List[str]] = None,
    estimated_size_gb: Optional[float] = None,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Update caching settings for a project (detected models, size estimate).
    Does not change enabled/disabled status.
    """
    settings = (await session.execute(
        select(ModelCachingSettings).where(
            and_(
                ModelCachingSettings.user_id == user.id,
                ModelCachingSettings.project_id == project_id,
            )
        )
    )).scalars().first()

    if not settings:
        raise HTTPException(404, "Model caching settings not found for this project")

    if settings.tenant_id != user.tenant_id:
        raise HTTPException(403, "Access denied")

    # Update fields if provided
    if detected_models is not None:
        settings.detected_models = detected_models
    if estimated_size_gb is not None:
        settings.estimated_size_gb = Decimal(str(estimated_size_gb))

    settings.updated_at = utcnow()

    await session.commit()
    await session.refresh(settings)

    return ModelCachingSettingsOut(**settings_to_dict(settings))
