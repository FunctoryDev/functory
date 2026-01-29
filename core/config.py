# core/config.py
"""
Configuration centrale de l'application.
Toutes les settings, constantes et variables d'environnement.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict

load_dotenv()

# ============================= TIMEZONE =========================================

UTC = timezone.utc


def utcnow() -> datetime:
    """Retourne l'heure actuelle en UTC."""
    return datetime.now(UTC)


# ============================= SETTINGS =========================================


class Settings(BaseModel):
    """Configuration de l'application via variables d'environnement."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    service_name: str = os.getenv("SERVICE_NAME", "Functory")
    jwt_secret: str = os.getenv(
        "JWT_SECRET",
        "4c1e7c5d188b863051b5bff9a1a623e7191dc9bdfcea555d25ef864308a133797fc6141533be40aa40a9f75544347c4c21024bfedbbe8ca90b0abb2ff28954e2",
    )
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "10080"))
    default_monthly_seconds: int = int(os.getenv("DEFAULT_MONTHLY_SECONDS", "10800"))
    cors_allow_origins: str = os.getenv("CORS_ALLOW_ORIGINS", "*")
    db_dsn: str = os.getenv("DB_DSN", "sqlite+aiosqlite:///./market.db")

    # OIDC
    oidc_enabled: bool = os.getenv("OIDC_ENABLED", "false").lower() in ("1", "true", "yes", "on")
    oidc_issuer: Optional[str] = os.getenv("OIDC_ISSUER")
    oidc_client_id: Optional[str] = os.getenv("OIDC_CLIENT_ID")
    oidc_client_secret: Optional[str] = os.getenv("OIDC_CLIENT_SECRET")
    oidc_redirect_uri: Optional[str] = os.getenv("OIDC_REDIRECT_URI")
    oidc_scopes: str = os.getenv("OIDC_SCOPES", "openid email profile")

    # Tokens & Billing (micro-tokens: 1000 micro-tokens = 1 token)
    # Cluster cost: 0.1 token/sec = 100 micro-tokens/sec
    token_rate_per_second: float = float(os.getenv("TOKEN_RATE_PER_SECOND", "100"))
    api_key_enc_secret: Optional[str] = os.getenv("API_KEY_ENC_SECRET")

    # Demo tokens (anonymous users)
    demo_ip_total_cap_tokens: int = int(os.getenv("DEMO_IP_TOTAL_CAP_TOKENS", "200"))
    demo_claim_grant_tokens: int = int(os.getenv("DEMO_CLAIM_GRANT_TOKENS", "200"))
    demo_token_ttl_days: int = int(os.getenv("DEMO_TOKEN_TTL_DAYS", "30"))
    demo_tokens_per_run: int = int(os.getenv("DEMO_TOKENS_PER_RUN", "1"))
    ip_hash_salt: str = os.getenv("IP_HASH_SALT", "")


SETTINGS = Settings()


# ============================= HELPERS ENV ======================================


def _env_any(*keys: str) -> str | None:
    """Récupère la première variable d'environnement non vide parmi les clés données."""
    for k in keys:
        v = os.getenv(k)
        if v:
            return v
    return None


# ============================= WINDMILL CONFIG ==================================

WM_BASE = (_env_any("WM_BASE_URL", "WINDMILL_URL", "WINDMILL_BASE_URL") or "").rstrip("/")
WM_WS = (_env_any("WM_WORKSPACE", "WINDMILL_WORKSPACE", "WINDMILL_WS") or "").strip("/")
WM_TOK = _env_any("WM_TOKEN", "WINDMILL_TOKEN") or ""

WINDMILL_TERMINAL = {"completed", "success", "failed", "crashed", "cancelled", "canceled"}
