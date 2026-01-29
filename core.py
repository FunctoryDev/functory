# core.py
"""
SHIM DE COMPATIBILITÉ - Ce fichier redirige vers le nouveau module core/

L'ancien fichier core.py monolithique a été refactorisé en modules séparés:

    core/
    ├── __init__.py      # Re-exports pour compatibilité
    ├── config.py        # Configuration et settings
    ├── models/          # Modèles SQLAlchemy
    │   ├── __init__.py
    │   ├── base.py      # Base, utcnow, UUID
    │   ├── auth.py      # Tenant, User, UserProfile, ApiKey, RevokedToken
    │   ├── functions.py # Function, FunctionVersion, FunctionExample
    │   ├── runs.py      # Run, UsageLedger
    │   ├── assets.py    # FileAsset, UploadSession
    │   ├── analytics.py # AnalyticEvent, DailyFunctionStats, FunctionTrendingCache
    │   ├── social.py    # UserFollow, FunctionFavorite, FunctionRating, FunctionReport, Feedback
    │   ├── monetization.py  # FunctionMonetization, FunctionLiquidity, TokenTransaction
    │   ├── compute.py   # ComputeTier, RuntimeEnvironment
    │   ├── demo.py      # AnonIpAllowance, DemoToken
    │   ├── ideas.py     # FunctionIdea, FunctionIdeaUpvote, FunctionIdeaCandidate, FunctionIdeaComment
    │   ├── content.py   # Article, ArticleComment, WaitlistEntry
    │   └── ai_usage.py  # AIUsageLog, AIUsageLimit, AIUsageAlert
    ├── database.py      # Engine et session
    ├── security.py      # JWT, hashing, encryption
    ├── auth/
    │   ├── __init__.py
    │   ├── dependencies.py  # dep_api_key, dep_jwt_user, etc.
    │   └── oidc.py          # OIDC utilities
    ├── billing.py       # Quotas et tokens
    └── helpers.py       # Visibility, analytics, monetization helpers

Pour migrer progressivement votre code:
    # Au lieu de:
    from core import User, Run, SETTINGS

    # Vous pouvez utiliser:
    from core.models import User, Run
    from core.config import SETTINGS
"""

# Re-export tout depuis le module core/
from core import *  # noqa: F401, F403

# Pour les fonctions avec underscore qui étaient utilisées directement
from core.helpers import (
    normalize_visibility_db_to_api as _normalize_visibility_db_to_api,
    is_public as _is_public,
    count_examples as _count_examples,
    day_floor as _day_floor,
    compute_price_tokens_for_run as _compute_price_tokens_for_run,
    norm_dep_item as _norm_dep_item,
    norm_dep_list as _norm_dep_list,
)

from core.auth.oidc import (
    oidc_metadata as _oidc_metadata,
    oidc_jwks as _oidc_jwks,
    pkce_pair as _pkce_pair,
    aud_ok as _aud_ok,
    _b64url_no_pad,
)

from core.security import (
    _enc_key_bytes,
)

# Import json pour compute_runtime_env_hash
import json
