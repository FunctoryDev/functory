# core/__init__.py
"""
Module Core - Point d'entrée principal.

Ce module re-exporte tous les éléments pour maintenir la compatibilité
avec l'ancien fichier core.py monolithique.

Structure:
- core/config.py      : Configuration et settings
- core/models/        : Modèles SQLAlchemy
- core/database.py    : Engine et sessions
- core/security.py    : JWT, hashing, encryption
- core/auth/          : Dependencies et OIDC
- core/billing.py     : Quotas et tokens
- core/helpers.py     : Utilitaires divers
"""

# ============================= CONFIG =====================================
from core.config import (
    UTC,
    utcnow,
    Settings,
    SETTINGS,
    WM_BASE,
    WM_WS,
    WM_TOK,
    WINDMILL_TERMINAL,
)

# ============================= MODELS =====================================
from core.models import (
    # Base
    Base,
    new_uuid,
    # Auth
    Tenant,
    User,
    UserProfile,
    ApiKey,
    RevokedToken,
    # Functions
    Function,
    FunctionVersion,
    FunctionExample,
    # Runs
    Run,
    UsageLedger,
    # Assets
    FileAsset,
    UploadSession,
    # Analytics
    AnalyticEvent,
    DailyFunctionStats,
    FunctionTrendingCache,
    # Social
    UserFollow,
    FunctionFavorite,
    FunctionRating,
    FunctionReport,
    Feedback,
    # Monetization
    FunctionMonetization,
    FunctionLiquidity,
    TokenTransaction,
    # Compute
    ComputeTier,
    RuntimeEnvironment,
    # Demo
    AnonIpAllowance,
    DemoToken,
    # Ideas
    FunctionIdea,
    FunctionIdeaUpvote,
    FunctionIdeaCandidate,
    FunctionIdeaComment,
    # Content
    Article,
    ArticleComment,
    WaitlistEntry,
    # AI Usage
    AIUsageLog,
    AIUsageLimit,
    AIUsageAlert,
    # SaaS
    SaasProduct,
    SaasFunction,
    SaasPlan,
    SaasPlanLimit,
    SaasSubscription,
    SaasUsage,
)

# ============================= DATABASE ===================================
from core.database import (
    engine,
    SessionLocal,
    get_session,
    AsyncSession,
)

# ============================= SECURITY ===================================
from core.security import (
    JWT_ALGO,
    jwt_create,
    jwt_decode,
    hash_password,
    verify_password,
    generate_api_key,
    hash_api_key,
    encrypt_full_api_key,
    decrypt_full_api_key,
    stable_hash,
    hash_ip,
    hash_ua,
)

# ============================= AUTH =======================================
from core.auth import (
    dep_api_key,
    dep_jwt_user,
    dep_admin,
    dep_optional_jwt_user,
)

# OIDC (avec noms compatibles)
from core.auth.oidc import (
    oidc_metadata as _oidc_metadata,
    oidc_jwks as _oidc_jwks,
    pkce_pair as _pkce_pair,
    aud_ok as _aud_ok,
    _b64url_no_pad,
)

# ============================= BILLING ====================================
from core.billing import (
    month_window,
    seconds_between,
    used_seconds_this_month,
    check_quota,
    tokens_balance,
    tokens_balance_cached,
    tokens_cost_for_seconds,
    add_token_transaction,
    ensure_expected_tokens,
    charge_run_tokens_if_needed,
    create_browser_api_key,
    get_active_browser_key,
)

# ============================= HELPERS ====================================
from core.helpers import (
    # Visibility
    Visibility,
    normalize_visibility_db_to_api as _normalize_visibility_db_to_api,
    is_public as _is_public,
    # Function helpers
    latest_version_for_function,
    count_examples as _count_examples,
    latest_in_list,
    # Analytics
    day_floor as _day_floor,
    emit_event,
    upsert_daily_stats_by_event,
    # Monetization
    compute_price_tokens_for_run as _compute_price_tokens_for_run,
    debit_price_tokens_if_needed,
    credit_creator_if_monetized,
    settle_monetization_for_run,
    # Runtime Environment
    norm_dep_item as _norm_dep_item,
    norm_dep_list as _norm_dep_list,
    compute_runtime_env_hash,
    get_or_create_runtime_env,
)

# ============================= EXPORTS ====================================
__all__ = [
    # Config
    "UTC",
    "utcnow",
    "Settings",
    "SETTINGS",
    "WM_BASE",
    "WM_WS",
    "WM_TOK",
    "WINDMILL_TERMINAL",
    # Models - Base
    "Base",
    "new_uuid",
    # Models - Auth
    "Tenant",
    "User",
    "UserProfile",
    "ApiKey",
    "RevokedToken",
    # Models - Functions
    "Function",
    "FunctionVersion",
    "FunctionExample",
    # Models - Runs
    "Run",
    "UsageLedger",
    # Models - Assets
    "FileAsset",
    "UploadSession",
    # Models - Analytics
    "AnalyticEvent",
    "DailyFunctionStats",
    "FunctionTrendingCache",
    # Models - Social
    "UserFollow",
    "FunctionFavorite",
    "FunctionRating",
    "FunctionReport",
    "Feedback",
    # Models - Monetization
    "FunctionMonetization",
    "FunctionLiquidity",
    "TokenTransaction",
    # Models - Compute
    "ComputeTier",
    "RuntimeEnvironment",
    # Models - Demo
    "AnonIpAllowance",
    "DemoToken",
    # Models - Ideas
    "FunctionIdea",
    "FunctionIdeaUpvote",
    "FunctionIdeaCandidate",
    "FunctionIdeaComment",
    # Models - Content
    "Article",
    "ArticleComment",
    "WaitlistEntry",
    # Models - AI Usage
    "AIUsageLog",
    "AIUsageLimit",
    "AIUsageAlert",
    # Models - SaaS
    "SaasProduct",
    "SaasFunction",
    "SaasPlan",
    "SaasPlanLimit",
    "SaasSubscription",
    "SaasUsage",
    # Database
    "engine",
    "SessionLocal",
    "get_session",
    "AsyncSession",
    # Security
    "JWT_ALGO",
    "jwt_create",
    "jwt_decode",
    "hash_password",
    "verify_password",
    "generate_api_key",
    "hash_api_key",
    "encrypt_full_api_key",
    "decrypt_full_api_key",
    "stable_hash",
    "hash_ip",
    "hash_ua",
    # Auth
    "dep_api_key",
    "dep_jwt_user",
    "dep_admin",
    "dep_optional_jwt_user",
    # Billing
    "month_window",
    "seconds_between",
    "used_seconds_this_month",
    "check_quota",
    "tokens_balance",
    "tokens_balance_cached",
    "tokens_cost_for_seconds",
    "add_token_transaction",
    "ensure_expected_tokens",
    "charge_run_tokens_if_needed",
    "create_browser_api_key",
    "get_active_browser_key",
    # Helpers
    "Visibility",
    "latest_version_for_function",
    "latest_in_list",
    "emit_event",
    "upsert_daily_stats_by_event",
    "debit_price_tokens_if_needed",
    "credit_creator_if_monetized",
    "settle_monetization_for_run",
    "compute_runtime_env_hash",
    "get_or_create_runtime_env",
    # Private helpers (pour compatibilité)
    "_normalize_visibility_db_to_api",
    "_is_public",
    "_count_examples",
    "_day_floor",
    "_compute_price_tokens_for_run",
    "_norm_dep_item",
    "_norm_dep_list",
    # OIDC private
    "_oidc_metadata",
    "_oidc_jwks",
    "_pkce_pair",
    "_aud_ok",
    "_b64url_no_pad",
]
