# core/auth/__init__.py
"""
Module d'authentification.
"""
from core.auth.dependencies import (
    dep_api_key,
    dep_jwt_user,
    dep_admin,
    dep_optional_jwt_user,
)
from core.auth.oidc import (
    oidc_metadata,
    oidc_jwks,
    pkce_pair,
    aud_ok,
    _b64url_no_pad,
)

__all__ = [
    # Dependencies
    "dep_api_key",
    "dep_jwt_user",
    "dep_admin",
    "dep_optional_jwt_user",
    # OIDC
    "oidc_metadata",
    "oidc_jwks",
    "pkce_pair",
    "aud_ok",
    "_b64url_no_pad",
]
