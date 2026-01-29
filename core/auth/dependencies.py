# core/auth/dependencies.py
"""
Dependencies FastAPI pour l'authentification.
"""
from __future__ import annotations

from typing import Optional

from fastapi import Depends, Header, HTTPException
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import utcnow
from core.database import get_session
from core.models import ApiKey, RevokedToken, User
from core.security import hash_api_key, jwt_decode

__all__ = [
    "dep_api_key",
    "dep_jwt_user",
    "dep_admin",
    "dep_optional_jwt_user",
]


async def dep_api_key(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
) -> ApiKey:
    """Dependency pour authentification par clé API."""
    key = None
    if x_api_key:
        key = x_api_key.strip()
    elif authorization and " " in authorization:
        scheme, token = authorization.split(" ", 1)
        if scheme.lower() in ("bearer", "apikey", "api-key", "token"):
            key = token.strip()

    if not key:
        raise HTTPException(401, "Missing API key")

    prefix = key.split(".", 1)[0] if "." in key else None
    if not prefix:
        raise HTTPException(401, "Invalid API key format")

    rec: ApiKey | None = (
        await session.execute(select(ApiKey).where(ApiKey.prefix == prefix))
    ).scalars().first()

    if not rec or not rec.active:
        raise HTTPException(401, "Invalid or inactive API key")

    if rec.expires_at and rec.expires_at <= utcnow():
        raise HTTPException(401, "API key expired")

    if rec.hash != hash_api_key(key):
        raise HTTPException(401, "Invalid API key")

    return rec


async def dep_jwt_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
) -> User:
    """Dependency pour authentification par JWT."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing Bearer token")

    token = authorization.split(" ", 1)[1].strip()

    try:
        claims = jwt_decode(token)
    except JWTError as e:
        raise HTTPException(401, f"Invalid or expired token: {e}")

    jti = claims.get("jti")
    if jti:
        rev = await session.get(RevokedToken, jti)
        if rev:
            raise HTTPException(401, "Token revoked")

    uid, tenant = claims.get("sub"), claims.get("tenant")
    if not uid or not tenant:
        raise HTTPException(401, "Invalid token claims")

    u: User | None = (
        await session.execute(select(User).where(User.id == uid))
    ).scalars().first()

    if not u or not u.is_active:
        raise HTTPException(401, "User not found or inactive")

    if u.tenant_id != tenant:
        raise HTTPException(401, "Tenant mismatch")

    setattr(u, "_jwt_claims", claims)
    return u


async def dep_admin(user: User = Depends(dep_jwt_user)) -> User:
    """Dependency pour vérifier les privilèges admin."""
    if not user.is_admin:
        raise HTTPException(403, "Admin privilege required")
    return user


async def dep_optional_jwt_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
) -> Optional[User]:
    """Dependency optionnelle pour JWT (retourne None si non authentifié)."""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None

    token = authorization.split(" ", 1)[1].strip()

    try:
        claims = jwt_decode(token)
    except JWTError:
        return None

    jti = claims.get("jti")
    if jti:
        rev = await session.get(RevokedToken, jti)
        if rev:
            return None

    uid, tenant = claims.get("sub"), claims.get("tenant")
    if not uid or not tenant:
        return None

    u: User | None = (
        await session.execute(select(User).where(User.id == uid))
    ).scalars().first()

    if not u or not u.is_active or u.tenant_id != tenant:
        return None

    setattr(u, "_jwt_claims", claims)
    return u
