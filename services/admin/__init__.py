# services/admin/__init__.py
from __future__ import annotations

from fastapi import APIRouter, Depends

from core import dep_admin
from .overview import router as overview_router
from .leaderboards import router as leaderboards_router
from .runs import router as runs_router
from .functions_quality import router as functions_quality_router
from .storage import router as storage_router
from .security import router as security_router
from .signups import router as signups_router
from .activation import router as activation_router
from .articles_import import router as articles_import_router
from .runs_stats import router as runs_stats_router
from .rate_limits import router as rate_limits_router
from .ghost_accounts import router as ghost_accounts_router
from .function_transfer import router as function_transfer_router

# 🔒 Tous les endpoints inclus ici sont automatiquement protégés par dep_admin
router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(dep_admin)],
)

router.include_router(overview_router)
router.include_router(leaderboards_router)
router.include_router(runs_router)
router.include_router(functions_quality_router)
router.include_router(storage_router)
router.include_router(security_router)
router.include_router(signups_router)
router.include_router(activation_router)
router.include_router(articles_import_router)
router.include_router(runs_stats_router)
router.include_router(rate_limits_router)
router.include_router(ghost_accounts_router)
router.include_router(function_transfer_router)
