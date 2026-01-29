# apis/gateway/routes/__init__.py
"""
Gateway API routes.
"""

from fastapi import APIRouter

from .health import router as health_router
from .submit import router as submit_router
from .func import router as func_router
from .metrics import router as metrics_router
from .download import router as download_router
from .modal import router as modal_router
from .liquidity import router as liquidity_router

router = APIRouter()

# Include all sub-routers
router.include_router(health_router)
router.include_router(submit_router)
router.include_router(func_router)
router.include_router(metrics_router)
router.include_router(download_router)
router.include_router(modal_router)
router.include_router(liquidity_router)

__all__ = ["router"]
