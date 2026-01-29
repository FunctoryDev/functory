# mcp/auth.py
"""
MCP Authentication Module.

Provides authentication for MCP endpoints using:
- API Key (X-API-Key header)
- JWT Bearer token (Authorization header)
- OAuth 2.1 (for external MCP clients)

This module integrates with Functory's existing auth system.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, ApiKey, User
from core.security import jwt_decode


@dataclass
class MCPAuthContext:
    """
    Authentication context for MCP requests.

    Contains all necessary information about the authenticated user/client.
    """
    user_id: str
    tenant_id: str
    api_key_id: Optional[str] = None
    api_key: Optional[ApiKey] = None
    user: Optional[User] = None
    is_admin: bool = False
    scopes: list[str] = None

    def __post_init__(self):
        if self.scopes is None:
            self.scopes = ["mcp:read", "mcp:execute"]

    def has_scope(self, scope: str) -> bool:
        """Check if context has a specific scope."""
        return scope in self.scopes or "mcp:admin" in self.scopes

    def can_execute(self) -> bool:
        """Check if context allows function execution."""
        return self.has_scope("mcp:execute") or self.has_scope("mcp:admin")

    def can_read(self) -> bool:
        """Check if context allows reading resources."""
        return self.has_scope("mcp:read") or self.has_scope("mcp:admin")

    def can_write(self) -> bool:
        """Check if context allows writing to datastore."""
        return self.has_scope("mcp:write") or self.has_scope("mcp:admin")


async def _lookup_api_key(
    session: AsyncSession,
    api_key_value: str,
) -> Optional[ApiKey]:
    """Look up an API key by its raw value."""
    from core.security import hash_api_key

    # Get prefix - API keys are formatted as "prefix.random" (e.g., "7670209e.xxx...")
    # The prefix is 8 hex characters before the dot
    if "." in api_key_value:
        prefix = api_key_value.split(".")[0]
    else:
        # Fallback: first 8 characters
        prefix = api_key_value[:8] if len(api_key_value) >= 8 else api_key_value

    # Hash the full key
    key_hash = hash_api_key(api_key_value)

    # Look up by prefix and hash
    result = await session.execute(
        select(ApiKey).where(
            ApiKey.prefix == prefix,
            ApiKey.hash == key_hash,
            ApiKey.active == True,
        )
    )
    return result.scalars().first()


async def _decode_jwt_user(
    session: AsyncSession,
    token: str,
) -> Optional[User]:
    """Decode JWT and look up user."""
    try:
        payload = jwt_decode(token)
        user_id = payload.get("sub")
        if not user_id:
            return None

        return await session.get(User, user_id)
    except Exception:
        return None


async def _extract_auth_from_request(
    request: Request,
    session: AsyncSession,
    x_api_key: Optional[str] = None,
    authorization: Optional[str] = None,
) -> Optional[MCPAuthContext]:
    """Extract authentication from request headers."""

    # 1. Try API Key authentication
    api_key_value = x_api_key
    if not api_key_value and authorization:
        # Some clients send API key as Bearer token
        if authorization.startswith("Bearer sk_"):
            api_key_value = authorization[7:]

    if api_key_value:
        api_key = await _lookup_api_key(session, api_key_value)
        if api_key:
            # Get user if associated
            user = None
            if api_key.user_id:
                user = await session.get(User, api_key.user_id)

            return MCPAuthContext(
                user_id=api_key.user_id or "",
                tenant_id=api_key.tenant_id,
                api_key_id=api_key.id,
                api_key=api_key,
                user=user,
                is_admin=user.is_admin if user else False,
                scopes=["mcp:read", "mcp:execute", "mcp:write"],
            )

    # 2. Try Bearer token authentication
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
        # Skip if it looks like an API key
        if not token.startswith("sk_"):
            # 2a. Try MCP OAuth token first (now async with database lookup)
            from mcp.oauth import validate_mcp_token
            mcp_token_info = await validate_mcp_token(session, token)
            if mcp_token_info:
                user = await session.get(User, mcp_token_info["user_id"])
                if user:
                    # Parse scopes from OAuth token
                    oauth_scopes = mcp_token_info.get("scope", "").split()
                    return MCPAuthContext(
                        user_id=user.id,
                        tenant_id=user.tenant_id,
                        user=user,
                        is_admin=user.is_admin,
                        scopes=oauth_scopes if oauth_scopes else ["mcp:read", "mcp:execute"],
                    )

            # 2b. Try JWT authentication (existing system tokens)
            user = await _decode_jwt_user(session, token)
            if user:
                return MCPAuthContext(
                    user_id=user.id,
                    tenant_id=user.tenant_id,
                    user=user,
                    is_admin=user.is_admin,
                    scopes=["mcp:read", "mcp:execute", "mcp:write"],
                )

    return None


def _get_base_url(request: Request) -> str:
    """Get base URL from request, respecting X-Forwarded headers."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.url.netloc)
    return f"{proto}://{host}"


async def dep_mcp_auth(
    request: Request,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
) -> MCPAuthContext:
    """
    FastAPI dependency for MCP authentication.

    Supports:
    - API Key (X-API-Key header)
    - JWT Bearer token (Authorization header)
    - MCP OAuth token (Authorization: Bearer <mcp_token>)

    Raises HTTPException 401 with WWW-Authenticate header if not authenticated.
    """
    auth = await _extract_auth_from_request(
        request, session, x_api_key, authorization
    )

    if not auth:
        # RFC 9728 requires WWW-Authenticate header with resource_metadata
        base_url = _get_base_url(request)
        raise HTTPException(
            status_code=401,
            detail={
                "error": "unauthorized",
                "message": "Valid API key, JWT token, or OAuth token required for MCP access",
                "hint": "Provide X-API-Key header or Authorization: Bearer <token>",
            },
            headers={
                "WWW-Authenticate": f'Bearer resource_metadata="{base_url}/.well-known/oauth-protected-resource"',
            },
        )

    return auth


async def dep_mcp_auth_optional(
    request: Request,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
) -> Optional[MCPAuthContext]:
    """
    FastAPI dependency for optional MCP authentication.

    Returns None if not authenticated (useful for public resources).
    """
    return await _extract_auth_from_request(
        request, session, x_api_key, authorization
    )


async def authenticate_websocket(
    websocket: WebSocket,
    session: AsyncSession,
) -> Optional[MCPAuthContext]:
    """
    Authenticate a WebSocket connection.

    Checks for auth in:
    1. Query parameters (?token=... or ?api_key=...)
    2. Headers (during handshake)
    """
    # Try query parameters
    token = websocket.query_params.get("token")
    api_key = websocket.query_params.get("api_key")

    if api_key:
        key = await _lookup_api_key(session, api_key)
        if key:
            user = None
            if key.user_id:
                user = await session.get(User, key.user_id)

            return MCPAuthContext(
                user_id=key.user_id or "",
                tenant_id=key.tenant_id,
                api_key_id=key.id,
                api_key=key,
                user=user,
                is_admin=user.is_admin if user else False,
                scopes=["mcp:read", "mcp:execute", "mcp:write"],
            )

    if token:
        user = await _decode_jwt_user(session, token)
        if user:
            return MCPAuthContext(
                user_id=user.id,
                tenant_id=user.tenant_id,
                user=user,
                is_admin=user.is_admin,
                scopes=["mcp:read", "mcp:execute", "mcp:write"],
            )

    # Try headers (may not work with all WebSocket clients)
    try:
        x_api_key = websocket.headers.get("x-api-key")
        authorization = websocket.headers.get("authorization")

        if x_api_key:
            key = await _lookup_api_key(session, x_api_key)
            if key:
                user = None
                if key.user_id:
                    user = await session.get(User, key.user_id)

                return MCPAuthContext(
                    user_id=key.user_id or "",
                    tenant_id=key.tenant_id,
                    api_key_id=key.id,
                    api_key=key,
                    user=user,
                    is_admin=user.is_admin if user else False,
                    scopes=["mcp:read", "mcp:execute", "mcp:write"],
                )

        if authorization and authorization.startswith("Bearer "):
            token = authorization[7:]
            if not token.startswith("sk_"):
                user = await _decode_jwt_user(session, token)
                if user:
                    return MCPAuthContext(
                        user_id=user.id,
                        tenant_id=user.tenant_id,
                        user=user,
                        is_admin=user.is_admin,
                        scopes=["mcp:read", "mcp:execute", "mcp:write"],
                    )
    except Exception:
        pass

    return None


def require_scope(scope: str):
    """
    Decorator/dependency factory to require a specific scope.

    Usage:
        @router.post("/admin/action")
        async def admin_action(auth: MCPAuthContext = Depends(require_scope("mcp:admin"))):
            ...
    """
    async def _check_scope(
        auth: MCPAuthContext = Depends(dep_mcp_auth),
    ) -> MCPAuthContext:
        if not auth.has_scope(scope):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "forbidden",
                    "message": f"Required scope '{scope}' not granted",
                    "scopes": auth.scopes,
                },
            )
        return auth

    return _check_scope
