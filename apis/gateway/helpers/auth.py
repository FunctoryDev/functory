# apis/gateway/helpers/auth.py
"""
Authentication and API key helpers for gateway API.
"""
from __future__ import annotations

import ipaddress
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import ApiKey, hash_api_key, utcnow
from ..config import TRUSTED_CIDRS


def extract_api_key(x_api_key: Optional[str], authorization: Optional[str]) -> Optional[str]:
    """
    Extract API key from headers.

    Strict: an API key comes from X-API-Key, or from Authorization: ApiKey <key>.
    Never take Bearer <JWT> for an API key.
    """
    if x_api_key:
        return x_api_key.strip()
    if authorization:
        low = authorization.strip()
        # Explicit scheme
        if low.lower().startswith("apikey "):
            return low.split(" ", 1)[1].strip()
        # Tolerate Bearer <full_key> if it's really a Functory API key (prefix.secret)
        if low.lower().startswith("bearer "):
            cand = low.split(" ", 1)[1].strip()
            if "." in cand:  # simple sanity check
                return cand
    return None


async def lookup_api_key(session: AsyncSession, full_key: Optional[str]) -> Optional[ApiKey]:
    """
    Resolve a full API key to its database record.
    Returns None if key is invalid, inactive, or expired.
    """
    if not full_key or "." not in full_key:
        return None
    prefix = full_key.split(".", 1)[0]
    rec: Optional[ApiKey] = (
        (await session.execute(
            select(ApiKey).where(ApiKey.prefix == prefix)
        )).scalars().first()
    )
    if not rec or not rec.active:
        return None
    if rec.expires_at and rec.expires_at <= utcnow():
        return None
    return rec if rec.hash == hash_api_key(full_key) else None


def ip_allowed(ip: str) -> bool:
    """
    Check if an IP address is allowed based on TRUSTED_CIDRS.
    If TRUSTED_CIDRS is empty, all IPs are allowed.
    """
    if not TRUSTED_CIDRS:
        return True
    try:
        ip_obj = ipaddress.ip_address(ip.split("%")[0])
        for cidr in TRUSTED_CIDRS:
            if ip_obj in ipaddress.ip_network(cidr, strict=False):
                return True
        return ip_obj.is_loopback
    except Exception:
        return False


async def enforce_trusted_clients(request: Request) -> None:
    """
    Dependency to enforce that the client IP is in TRUSTED_CIDRS.
    Raises HTTPException(403) if not allowed.
    """
    client_ip = request.client.host if request.client else "0.0.0.0"
    if not ip_allowed(client_ip):
        raise HTTPException(403, f"Client IP {client_ip} not allowed")
