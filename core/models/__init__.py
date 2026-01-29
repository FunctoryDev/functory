# core/models/__init__.py
"""
Modèles SQLAlchemy - Export centralisé.
"""
from core.models.base import Base, utcnow, UTC, new_uuid

# Auth
from core.models.auth import (
    Tenant,
    User,
    UserProfile,
    ApiKey,
    RevokedToken,
    # MCP OAuth
    MCPAuthorizationCode,
    MCPAccessToken,
    MCPRefreshToken,
    MCPRegisteredClient,
)

# Functions
from core.models.functions import (
    Function,
    FunctionVersion,
    FunctionExample,
)

# Runs
from core.models.runs import (
    Run,
    UsageLedger,
)

# Assets
from core.models.assets import (
    FileAsset,
    UploadSession,
)

# Analytics
from core.models.analytics import (
    AnalyticEvent,
    DailyFunctionStats,
    FunctionTrendingCache,
)

# Social
from core.models.social import (
    UserFollow,
    FunctionFavorite,
    FunctionRating,
    FunctionReport,
    Feedback,
)

# Monetization
from core.models.monetization import (
    FunctionMonetization,
    FunctionLiquidity,
    TokenTransaction,
)

# Compute
from core.models.compute import (
    ComputeTier,
    RuntimeEnvironment,
)

# Demo
from core.models.demo import (
    AnonIpAllowance,
    DemoToken,
)

# Ideas
from core.models.ideas import (
    FunctionIdea,
    FunctionIdeaUpvote,
    FunctionIdeaCandidate,
    FunctionIdeaComment,
)

# Content
from core.models.content import (
    Article,
    ArticleComment,
    WaitlistEntry,
)

# AI Usage
from core.models.ai_usage import (
    AIUsageLog,
    AIUsageLimit,
    AIUsageAlert,
)

# SaaS
from core.models.saas import (
    SaasProduct,
    SaasFunction,
    SaasPlan,
    SaasPlanLimit,
    SaasSubscription,
    SaasUsage,
)

# MCP Datastore
from core.models.datastore import DatastoreEntry

# Model Caching
from core.models.model_caching import (
    ModelCachingSettings,
    ModelCachingUsage,
)

# Ghost Accounts
from core.models.ghost import (
    GhostAccountMeta,
    GhostAutomation,
    GhostAutomationLog,
)

__all__ = [
    # Base
    "Base",
    "utcnow",
    "UTC",
    "new_uuid",
    # Auth
    "Tenant",
    "User",
    "UserProfile",
    "ApiKey",
    "RevokedToken",
    # MCP OAuth
    "MCPAuthorizationCode",
    "MCPAccessToken",
    "MCPRefreshToken",
    "MCPRegisteredClient",
    # Functions
    "Function",
    "FunctionVersion",
    "FunctionExample",
    # Runs
    "Run",
    "UsageLedger",
    # Assets
    "FileAsset",
    "UploadSession",
    # Analytics
    "AnalyticEvent",
    "DailyFunctionStats",
    "FunctionTrendingCache",
    # Social
    "UserFollow",
    "FunctionFavorite",
    "FunctionRating",
    "FunctionReport",
    "Feedback",
    # Monetization
    "FunctionMonetization",
    "FunctionLiquidity",
    "TokenTransaction",
    # Compute
    "ComputeTier",
    "RuntimeEnvironment",
    # Demo
    "AnonIpAllowance",
    "DemoToken",
    # Ideas
    "FunctionIdea",
    "FunctionIdeaUpvote",
    "FunctionIdeaCandidate",
    "FunctionIdeaComment",
    # Content
    "Article",
    "ArticleComment",
    "WaitlistEntry",
    # AI Usage
    "AIUsageLog",
    "AIUsageLimit",
    "AIUsageAlert",
    # SaaS
    "SaasProduct",
    "SaasFunction",
    "SaasPlan",
    "SaasPlanLimit",
    "SaasSubscription",
    "SaasUsage",
    # MCP Datastore
    "DatastoreEntry",
    # Model Caching
    "ModelCachingSettings",
    "ModelCachingUsage",
    # Ghost Accounts
    "GhostAccountMeta",
    "GhostAutomation",
    "GhostAutomationLog",
]
