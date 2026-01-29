# core/auth/oidc.py
"""
Utilitaires OIDC (OpenID Connect).
"""
from __future__ import annotations

import base64
import hashlib
import os
import time
from typing import Any

import httpx
from fastapi import HTTPException

from core.config import SETTINGS

__all__ = [
    "oidc_metadata",
    "oidc_jwks",
    "pkce_pair",
    "aud_ok",
    "_b64url_no_pad",
]

# ============================= CACHE ===============================

_OIDC_META_CACHE: dict[str, Any] | None = None
_OIDC_JWKS_CACHE: dict[str, Any] | None = None
_OIDC_JWKS_TS: float | None = None


# ============================= OIDC ================================


async def oidc_metadata() -> dict:
    """Récupère les métadonnées OIDC du provider."""
    global _OIDC_META_CACHE

    if _OIDC_META_CACHE:
        return _OIDC_META_CACHE

    if not (SETTINGS.oidc_enabled and SETTINGS.oidc_issuer):
        raise HTTPException(503, "OIDC non configuré")

    well_known = SETTINGS.oidc_issuer.rstrip("/") + "/.well-known/openid-configuration"

    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(well_known)
        r.raise_for_status()
        _OIDC_META_CACHE = r.json()
        return _OIDC_META_CACHE


async def oidc_jwks() -> dict:
    """Récupère les clés JWKS du provider OIDC."""
    global _OIDC_JWKS_CACHE, _OIDC_JWKS_TS

    now = time.time()
    if _OIDC_JWKS_CACHE and _OIDC_JWKS_TS and (now - _OIDC_JWKS_TS) < 3600:
        return _OIDC_JWKS_CACHE

    md = await oidc_metadata()

    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(md["jwks_uri"])
        r.raise_for_status()
        _OIDC_JWKS_CACHE, _OIDC_JWKS_TS = r.json(), now
        return _OIDC_JWKS_CACHE


def _b64url_no_pad(b: bytes) -> str:
    """Encode en base64url sans padding."""
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def pkce_pair() -> tuple[str, str]:
    """Génère une paire PKCE (verifier, challenge)."""
    verifier = _b64url_no_pad(os.urandom(32))
    challenge = _b64url_no_pad(hashlib.sha256(verifier.encode()).digest())
    return verifier, challenge


def aud_ok(aud: Any, client_id: str) -> bool:
    """Vérifie si l'audience contient le client_id."""
    if isinstance(aud, str):
        return aud == client_id
    if isinstance(aud, list):
        return client_id in aud
    return False
