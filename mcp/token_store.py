"""
MCP OAuth Token Store - PostgreSQL persistence.

This module replaces the in-memory dictionaries in oauth.py with
persistent PostgreSQL storage for OAuth tokens and codes.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta, timezone
from typing import Any, Dict, Optional

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import utcnow

logger = logging.getLogger(__name__)
from core.models.auth import (
    MCPAccessToken,
    MCPAuthorizationCode,
    MCPRefreshToken,
    MCPRegisteredClient,
)


# ===================== Authorization Codes =====================


async def store_auth_code(
    session: AsyncSession,
    code: str,
    client_id: str,
    user_id: str,
    redirect_uri: str,
    scope: str,
    code_challenge: Optional[str] = None,
    code_challenge_method: str = "S256",
    expires_in: int = 600,  # 10 minutes
) -> None:
    """Store an authorization code in the database."""
    now = utcnow()
    expires_at = now + timedelta(seconds=expires_in)
    logger.info(f"[token_store] Storing auth code: code={code[:8]}..., client={client_id}, user={user_id}")
    logger.info(f"[token_store] expires_at={expires_at} (tzinfo={expires_at.tzinfo}), now={now} (tzinfo={now.tzinfo})")

    try:
        entry = MCPAuthorizationCode(
            code=code,
            client_id=client_id,
            user_id=user_id,
            redirect_uri=redirect_uri,
            scope=scope,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
            expires_at=expires_at,
        )
        session.add(entry)
        await session.flush()
        logger.info(f"[token_store] Auth code flushed to session successfully")
    except Exception as e:
        logger.error(f"[token_store] ERROR storing auth code: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise


async def get_auth_code(
    session: AsyncSession, code: str
) -> Optional[MCPAuthorizationCode]:
    """
    Retrieve and delete an authorization code (one-time use).

    Returns None if the code is not found or expired.
    """
    now = utcnow()
    logger.info(f"[token_store] Looking up auth code: {code[:8]}...")
    logger.info(f"[token_store] Current time (utcnow): {now}, tzinfo: {now.tzinfo}")

    try:
        # Query WITHOUT expiry check first - we'll check manually to handle timezone issues
        result = await session.execute(
            select(MCPAuthorizationCode).where(
                MCPAuthorizationCode.code == code,
            )
        )
        auth_code = result.scalars().first()

        if auth_code:
            # Manual expiry check with better logging
            expires_at = auth_code.expires_at
            logger.info(f"[token_store] Found code, expires_at: {expires_at}, tzinfo: {expires_at.tzinfo if expires_at else None}")

            # Handle timezone-naive datetimes from database
            if expires_at.tzinfo is None:
                # Assume UTC if no timezone info (common with some database configs)
                expires_at = expires_at.replace(tzinfo=timezone.utc)
                logger.info(f"[token_store] Added UTC timezone to expires_at: {expires_at}")

            # Check if expired
            if expires_at <= now:
                logger.warning(f"[token_store] Code EXPIRED: expires_at={expires_at}, now={now}")
                return None

            # Code is valid - delete it (one-time use) and return
            logger.info(f"[token_store] Auth code VALID: expires_at={auth_code.expires_at}, client={auth_code.client_id}")
            await session.delete(auth_code)
            await session.flush()
            logger.info(f"[token_store] Auth code deleted (one-time use)")
            return auth_code
        else:
            logger.warning(f"[token_store] Code NOT FOUND in database at all!")
            return None

    except Exception as e:
        logger.error(f"[token_store] ERROR looking up auth code: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None


async def get_auth_code_as_dict(session: AsyncSession, code: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve an authorization code as a dictionary (for compatibility with existing code).

    Returns None if the code is not found or expired.
    The code is deleted after retrieval (one-time use).
    """
    auth_code = await get_auth_code(session, code)
    if not auth_code:
        return None

    return {
        "client_id": auth_code.client_id,
        "user_id": auth_code.user_id,
        "redirect_uri": auth_code.redirect_uri,
        "scope": auth_code.scope,
        "code_challenge": auth_code.code_challenge,
        "code_challenge_method": auth_code.code_challenge_method,
        "expires_at": auth_code.expires_at.timestamp(),
    }


# ===================== Access Tokens =====================


async def store_access_token(
    session: AsyncSession,
    token: str,
    client_id: str,
    user_id: str,
    scope: str,
    expires_in: int = 3600,  # 1 hour
) -> None:
    """Store an access token in the database."""
    entry = MCPAccessToken(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        token_prefix=token[:12],
        client_id=client_id,
        user_id=user_id,
        scope=scope,
        expires_at=utcnow() + timedelta(seconds=expires_in),
    )
    session.add(entry)
    await session.flush()


async def validate_access_token(
    session: AsyncSession, token: str
) -> Optional[MCPAccessToken]:
    """
    Validate and return an access token.

    Returns None if the token is not found, expired, or revoked.
    """
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    result = await session.execute(
        select(MCPAccessToken).where(
            MCPAccessToken.token_hash == token_hash,
            MCPAccessToken.expires_at > utcnow(),
            MCPAccessToken.revoked_at.is_(None),
        )
    )
    return result.scalars().first()


async def validate_access_token_as_dict(
    session: AsyncSession, token: str
) -> Optional[Dict[str, Any]]:
    """
    Validate and return an access token as a dictionary.

    Returns None if the token is not found, expired, or revoked.
    """
    access_token = await validate_access_token(session, token)
    if not access_token:
        return None

    return {
        "user_id": access_token.user_id,
        "client_id": access_token.client_id,
        "scope": access_token.scope,
        "expires_at": access_token.expires_at.timestamp(),
    }


# ===================== Refresh Tokens =====================


async def store_refresh_token(
    session: AsyncSession,
    token: str,
    client_id: str,
    user_id: str,
    scope: str,
    expires_in: int = 86400 * 30,  # 30 days
) -> None:
    """Store a refresh token in the database."""
    entry = MCPRefreshToken(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        client_id=client_id,
        user_id=user_id,
        scope=scope,
        expires_at=utcnow() + timedelta(seconds=expires_in),
    )
    session.add(entry)
    await session.flush()


async def validate_refresh_token(
    session: AsyncSession, token: str
) -> Optional[MCPRefreshToken]:
    """
    Validate and return a refresh token.

    Returns None if the token is not found, expired, or revoked.
    """
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    result = await session.execute(
        select(MCPRefreshToken).where(
            MCPRefreshToken.token_hash == token_hash,
            MCPRefreshToken.expires_at > utcnow(),
            MCPRefreshToken.revoked_at.is_(None),
        )
    )
    return result.scalars().first()


async def validate_refresh_token_as_dict(
    session: AsyncSession, token: str
) -> Optional[Dict[str, Any]]:
    """
    Validate and return a refresh token as a dictionary.

    Returns None if the token is not found, expired, or revoked.
    """
    refresh_token = await validate_refresh_token(session, token)
    if not refresh_token:
        return None

    return {
        "user_id": refresh_token.user_id,
        "client_id": refresh_token.client_id,
        "scope": refresh_token.scope,
    }


# ===================== Token Revocation =====================


async def revoke_token(session: AsyncSession, token: str) -> None:
    """
    Revoke an access token or refresh token.

    This marks the token as revoked without deleting it,
    preserving the audit trail.
    """
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = utcnow()

    # Revoke access token
    await session.execute(
        update(MCPAccessToken)
        .where(MCPAccessToken.token_hash == token_hash)
        .values(revoked_at=now)
    )

    # Revoke refresh token
    await session.execute(
        update(MCPRefreshToken)
        .where(MCPRefreshToken.token_hash == token_hash)
        .values(revoked_at=now)
    )

    await session.flush()


async def revoke_all_user_tokens(session: AsyncSession, user_id: str) -> int:
    """
    Revoke all tokens for a specific user.

    Returns the total number of tokens revoked.
    """
    now = utcnow()

    # Revoke all access tokens
    r1 = await session.execute(
        update(MCPAccessToken)
        .where(
            MCPAccessToken.user_id == user_id,
            MCPAccessToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    # Revoke all refresh tokens
    r2 = await session.execute(
        update(MCPRefreshToken)
        .where(
            MCPRefreshToken.user_id == user_id,
            MCPRefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    await session.flush()
    return r1.rowcount + r2.rowcount


# ===================== Cleanup =====================


async def cleanup_expired_tokens(session: AsyncSession) -> int:
    """
    Clean up expired tokens from the database.

    Returns the total number of entries deleted.
    """
    now = utcnow()
    grace = now - timedelta(hours=24)  # Keep for 24h after expiry for debugging

    # Delete expired authorization codes
    r1 = await session.execute(
        delete(MCPAuthorizationCode).where(MCPAuthorizationCode.expires_at < now)
    )

    # Delete expired access tokens (with grace period)
    r2 = await session.execute(
        delete(MCPAccessToken).where(MCPAccessToken.expires_at < grace)
    )

    # Delete expired refresh tokens (with grace period)
    r3 = await session.execute(
        delete(MCPRefreshToken).where(MCPRefreshToken.expires_at < grace)
    )

    await session.flush()
    return r1.rowcount + r2.rowcount + r3.rowcount


# ===================== Registered Clients =====================


async def store_registered_client(
    session: AsyncSession,
    client_id: str,
    client_name: str,
    redirect_uris: list[str],
    grant_types: list[str],
    token_endpoint_auth_method: str = "none",
    client_secret_hash: Optional[str] = None,
) -> None:
    """Store a dynamically registered client in the database."""
    entry = MCPRegisteredClient(
        client_id=client_id,
        client_secret_hash=client_secret_hash,
        client_name=client_name,
        redirect_uris=json.dumps(redirect_uris),
        grant_types=",".join(grant_types),
        token_endpoint_auth_method=token_endpoint_auth_method,
    )
    session.add(entry)
    await session.flush()


async def get_registered_client(
    session: AsyncSession, client_id: str
) -> Optional[MCPRegisteredClient]:
    """Get a registered client by client_id."""
    return await session.get(MCPRegisteredClient, client_id)


async def get_registered_client_as_dict(
    session: AsyncSession, client_id: str
) -> Optional[Dict[str, Any]]:
    """Get a registered client as a dictionary."""
    client = await get_registered_client(session, client_id)
    if not client:
        return None

    return {
        "client_id": client.client_id,
        "client_secret_hash": client.client_secret_hash,
        "client_name": client.client_name,
        "redirect_uris": json.loads(client.redirect_uris),
        "grant_types": client.grant_types.split(","),
        "token_endpoint_auth_method": client.token_endpoint_auth_method,
        "created_at": client.created_at.timestamp(),
    }


# ===================== Known Clients (Claude, ChatGPT, etc.) =====================


KNOWN_CLIENTS: Dict[str, Dict[str, Any]] = {
    "claude": {
        "client_id": "claude",
        "client_name": "Claude AI (Anthropic)",
        "redirect_uris": ["https://claude.ai/api/mcp/auth_callback"],
        "grant_types": ["authorization_code"],
        "token_endpoint_auth_method": "none",
    },
    "chatgpt": {
        "client_id": "chatgpt",
        "client_name": "ChatGPT (OpenAI)",
        "redirect_uris": ["https://chat.openai.com/aip/plugin/oauth/callback"],
        "grant_types": ["authorization_code"],
        "token_endpoint_auth_method": "none",
    },
}


async def get_client(session: AsyncSession, client_id: str) -> Optional[Dict[str, Any]]:
    """
    Get a client by client_id.

    First checks known clients (Claude, ChatGPT), then checks
    dynamically registered clients in the database.
    """
    # 1. Check known clients
    if client_id in KNOWN_CLIENTS:
        return KNOWN_CLIENTS[client_id]

    # 2. Check dynamically registered clients
    return await get_registered_client_as_dict(session, client_id)
