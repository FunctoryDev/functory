# mcp/oauth.py
"""
MCP OAuth 2.1 Authorization Server.

Implements OAuth 2.1 endpoints required by the MCP specification:
- GET /authorize - Authorization endpoint
- POST /token - Token endpoint
- POST /register - Dynamic client registration (optional)
- GET /.well-known/oauth-authorization-server - Server metadata
- GET /.well-known/oauth-protected-resource - Protected resource metadata

References:
- MCP Authorization Spec: https://modelcontextprotocol.io/specification/2025-03-26/basic/authorization
- RFC 8414: OAuth 2.0 Authorization Server Metadata
- RFC 9728: OAuth 2.0 Protected Resource Metadata
- RFC 7636: PKCE
"""
from __future__ import annotations

import hashlib
import os
import secrets
import time
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Cookie, Depends, Form, Header, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, User, ApiKey
from core.security import jwt_create, jwt_decode

import logging
logger = logging.getLogger(__name__)

router = APIRouter(tags=["oauth"])

# ============================= Token Store =============================
# Tokens are now stored in PostgreSQL via mcp/token_store.py
# Only _PENDING_AUTH remains in-memory (short-lived, consent flow only)

from mcp import token_store

# Pending authorizations (for consent flow): state -> {client_id, redirect_uri, scope, code_challenge, ...}
# This is kept in-memory because it's very short-lived (10 min max) and only used during the OAuth flow
_PENDING_AUTH: Dict[str, Dict[str, Any]] = {}


# ============================= Configuration =============================

MCP_OAUTH_CONFIG = {
    "issuer": None,  # Set dynamically from request
    "authorization_code_lifetime": 600,  # 10 minutes
    "access_token_lifetime": 3600,  # 1 hour
    "refresh_token_lifetime": 86400 * 30,  # 30 days
    "scopes_supported": ["mcp:read", "mcp:execute", "mcp:write", "mcp:admin", "openid", "profile", "email"],
    "default_scopes": ["mcp:read", "mcp:execute"],
}


# ============================= Helpers =============================

def _get_base_url(request: Request) -> str:
    """Get base URL from request, respecting X-Forwarded headers."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.url.netloc)
    return f"{proto}://{host}"


def _generate_code() -> str:
    """Generate a secure authorization code."""
    return secrets.token_urlsafe(32)


def _generate_token() -> str:
    """Generate a secure access/refresh token."""
    return secrets.token_urlsafe(48)


def _hash_code_verifier(verifier: str) -> str:
    """Hash a PKCE code verifier using S256."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    # base64url encode without padding
    import base64
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _verify_pkce(code_verifier: str, code_challenge: str, method: str = "S256") -> bool:
    """Verify PKCE code_verifier against code_challenge."""
    if method == "S256":
        computed = _hash_code_verifier(code_verifier)
        return secrets.compare_digest(computed, code_challenge)
    elif method == "plain":
        return secrets.compare_digest(code_verifier, code_challenge)
    return False


def _cleanup_expired():
    """Clean up expired pending authorizations (in-memory only)."""
    now = time.time()

    # Clean pending auths (the only in-memory store remaining)
    expired_pending = [k for k, v in _PENDING_AUTH.items() if v.get("expires_at", 0) < now]
    for k in expired_pending:
        del _PENDING_AUTH[k]

    # Note: Auth codes and tokens are cleaned up by token_store.cleanup_expired_tokens()
    # which should be called periodically (e.g., via a background task)


# ============================= Metadata Endpoints =============================


@router.get("/.well-known/oauth-authorization-server")
async def oauth_authorization_server_metadata(request: Request):
    """
    OAuth 2.0 Authorization Server Metadata (RFC 8414).

    This endpoint is required for MCP OAuth discovery.
    """
    base_url = _get_base_url(request)

    return JSONResponse({
        "issuer": base_url,
        "authorization_endpoint": f"{base_url}/authorize",
        "token_endpoint": f"{base_url}/token",
        "registration_endpoint": f"{base_url}/register",
        "jwks_uri": f"{base_url}/.well-known/jwks.json",
        "scopes_supported": MCP_OAUTH_CONFIG["scopes_supported"],
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
        "code_challenge_methods_supported": ["S256"],
        "service_documentation": f"{base_url}/docs",
        # MCP-specific
        "mcp_endpoint": f"{base_url}/mcp",
    })


@router.get("/.well-known/oauth-protected-resource")
async def oauth_protected_resource_metadata(request: Request):
    """
    OAuth 2.0 Protected Resource Metadata (RFC 9728).

    This endpoint tells MCP clients where to get authorization.
    """
    base_url = _get_base_url(request)

    return JSONResponse({
        "resource": f"{base_url}/mcp",
        "authorization_servers": [base_url],
        "scopes_supported": MCP_OAUTH_CONFIG["scopes_supported"],
        "bearer_methods_supported": ["header"],
        "resource_documentation": f"{base_url}/docs",
    })


# ============================= Authorization Endpoint =============================


async def _get_current_user_from_cookie(request: Request, session: AsyncSession) -> Optional[User]:
    """
    Try to get current user from JWT cookie or Authorization header.
    Returns None if not authenticated.
    """
    # Check for JWT in cookie (set by frontend after OIDC login)
    # The frontend stores the token in localStorage, but we can check for API key cookie

    # Try Authorization header first (for API clients)
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:]
        try:
            claims = jwt_decode(token)
            user_id = claims.get("sub")
            if user_id:
                return await session.get(User, user_id)
        except Exception:
            pass

    # Check for token in query params (passed from frontend redirect)
    token = request.query_params.get("_ft")  # Functory token
    if token:
        try:
            claims = jwt_decode(token)
            user_id = claims.get("sub")
            if user_id:
                return await session.get(User, user_id)
        except Exception:
            pass

    return None


@router.get("/authorize")
async def authorize_get(
    request: Request,
    response_type: str = Query(...),
    client_id: str = Query(...),
    redirect_uri: str = Query(...),
    scope: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    code_challenge: Optional[str] = Query(None),
    code_challenge_method: Optional[str] = Query("S256"),
    session: AsyncSession = Depends(get_session),
):
    """
    OAuth 2.0 Authorization Endpoint.

    Redirects to frontend /mcp/auth page which:
    1. Checks localStorage for existing JWT token (same origin as frontend)
    2. If found -> redirects to backend /mcp/oauth/consent with token
    3. If not found -> shows login button
    """
    _cleanup_expired()
    base_url = _get_base_url(request)

    # Validate response_type
    if response_type != "code":
        return _auth_error_redirect(
            redirect_uri, "unsupported_response_type",
            "Only 'code' response type is supported", state
        )

    # PKCE is required for MCP
    if not code_challenge:
        return _auth_error_redirect(
            redirect_uri, "invalid_request",
            "code_challenge is required (PKCE)", state
        )

    if code_challenge_method not in ("S256", "plain"):
        return _auth_error_redirect(
            redirect_uri, "invalid_request",
            "code_challenge_method must be S256 or plain", state
        )

    # Parse and validate scopes
    requested_scopes = scope.split() if scope else MCP_OAUTH_CONFIG["default_scopes"]
    valid_scopes = [s for s in requested_scopes if s in MCP_OAUTH_CONFIG["scopes_supported"]]
    if not valid_scopes:
        valid_scopes = MCP_OAUTH_CONFIG["default_scopes"]

    # Store pending authorization
    pending_id = secrets.token_urlsafe(16)
    _PENDING_AUTH[pending_id] = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": " ".join(valid_scopes),
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": code_challenge_method,
        "expires_at": time.time() + 600,  # 10 min to complete auth
    }

    # Redirect to frontend /mcp/auth page (same origin as where JWT is stored)
    # The frontend will check localStorage and redirect back to backend with token
    frontend_auth_url = f"{base_url}/mcp/auth?pending_id={pending_id}"
    return RedirectResponse(frontend_auth_url, status_code=302)


@router.get("/mcp/oauth/consent")
async def authorize_consent(
    request: Request,
    pending_id: str = Query(...),
    _ft: str = Query(None),  # Functory token from localStorage
    session: AsyncSession = Depends(get_session),
):
    """
    Show the consent page for MCP authorization.
    Called after verifying user is logged in (token passed from client-side check).
    """
    _cleanup_expired()
    base_url = _get_base_url(request)

    pending = _PENDING_AUTH.get(pending_id)
    if not pending:
        return HTMLResponse(_render_error_page("Authorization Expired", "This authorization request has expired. Please try again.", base_url))

    # Verify the token and get user
    current_user = None
    token_error = None
    if _ft:
        try:
            # URL decode the token in case it was double-encoded
            token = urllib.parse.unquote(_ft)
            claims = jwt_decode(token)
            user_id = claims.get("sub")
            if user_id:
                current_user = await session.get(User, user_id)
                if not current_user:
                    token_error = f"User {user_id} not found in database"
            else:
                token_error = "No 'sub' claim in token"
        except Exception as e:
            token_error = str(e)
            import logging
            logging.warning(f"MCP OAuth token decode error: {e}")

    if not current_user:
        # Token invalid or expired - clear it and redirect to auth
        # We return a page that clears localStorage and redirects to login
        return HTMLResponse(_render_token_expired_page(pending_id, base_url))

    # Show consent page
    return HTMLResponse(_render_consent_page(
        pending_id,
        pending["client_id"],
        pending["scope"].split(),
        base_url,
        current_user
    ))


@router.get("/mcp/oauth/callback")
async def mcp_oauth_callback(
    request: Request,
    pending_id: str = Query(None),
    session: AsyncSession = Depends(get_session),
):
    """
    Callback page after OIDC login.
    This page reads the token from URL hash and redirects to consent.
    """
    _cleanup_expired()
    base_url = _get_base_url(request)

    if not pending_id:
        return HTMLResponse(_render_error_page("Missing Parameter", "No pending authorization found.", base_url))

    pending = _PENDING_AUTH.get(pending_id)
    if not pending:
        return HTMLResponse(_render_error_page("Authorization Expired", "This authorization request has expired. Please try again.", base_url))

    # Return a page that extracts token from hash/localStorage and redirects to consent
    return HTMLResponse(f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Completing login... - Functory</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif;
            background: #fafafa;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
        }}
        .container {{ text-align: center; }}
        .spinner {{
            width: 48px;
            height: 48px;
            border: 3px solid #e5e5e5;
            border-top-color: #000;
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 24px;
        }}
        @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
        p {{ color: #666; font-size: 15px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="spinner"></div>
        <p>Completing login...</p>
    </div>
    <script>
        (function() {{
            const pendingId = "{pending_id}";
            const baseUrl = "{base_url}";

            // Check hash for token (OIDC callback puts it there)
            const hash = window.location.hash;
            if (hash && hash.includes("token=")) {{
                const params = new URLSearchParams(hash.slice(1));
                const token = params.get("token");
                const apiKey = params.get("apiKey");
                if (token) localStorage.setItem("jwt", token);
                if (apiKey) localStorage.setItem("apiKey", apiKey);
            }}

            // Now get token from localStorage
            let jwt = localStorage.getItem("jwt");

            // Handle JSON.stringify'd tokens (frontend stores as JSON string)
            if (jwt && jwt.startsWith('"') && jwt.endsWith('"')) {{
                try {{ jwt = JSON.parse(jwt); }} catch (e) {{}}
            }}

            if (jwt && jwt.length > 10) {{
                // Clear the MCP pending from session
                sessionStorage.removeItem("mcp_pending_id");
                // Redirect to consent page
                window.location.href = baseUrl + "/mcp/oauth/consent?pending_id=" + pendingId + "&_ft=" + encodeURIComponent(jwt);
            }} else {{
                // Still no token, show error
                document.body.innerHTML = '<div class="container"><p style="color:#c00;">Login failed. Please try again.</p><a href="' + baseUrl + '" style="color:#000;margin-top:16px;display:inline-block;">Go to Functory</a></div>';
            }}
        }})();
    </script>
</body>
</html>
""")


@router.post("/authorize")
async def authorize_post(
    request: Request,
    pending_id: str = Form(...),
    user_id: str = Form(...),
    action: str = Form("approve"),
    session: AsyncSession = Depends(get_session),
):
    """
    Handle consent form submission.
    """
    _cleanup_expired()
    base_url = _get_base_url(request)

    # Get pending authorization
    pending = _PENDING_AUTH.get(pending_id)
    if not pending:
        return HTMLResponse(_render_error_page("Authorization Expired", "This authorization request has expired. Please try again.", base_url))

    redirect_uri = pending["redirect_uri"]
    state = pending.get("state")

    # User denied
    if action == "deny":
        del _PENDING_AUTH[pending_id]
        return _auth_error_redirect(redirect_uri, "access_denied", "User denied the request", state)

    # Get user
    user = await session.get(User, user_id)
    if not user:
        return HTMLResponse(_render_error_page("User Not Found", "Could not find your account.", base_url))

    # Generate authorization code and store in database
    code = _generate_code()
    logger.info(f"[MCP OAuth] Generating auth code for user={user.id}, client={pending['client_id']}")
    logger.info(f"[MCP OAuth] Code (first 8 chars): {code[:8]}...")

    await token_store.store_auth_code(
        session=session,
        code=code,
        client_id=pending["client_id"],
        user_id=user.id,
        redirect_uri=pending["redirect_uri"],
        scope=pending["scope"],
        code_challenge=pending["code_challenge"],
        code_challenge_method=pending["code_challenge_method"],
        expires_in=MCP_OAUTH_CONFIG["authorization_code_lifetime"],
    )

    # Commit the transaction to persist the authorization code
    await session.commit()
    logger.info(f"[MCP OAuth] Auth code committed to database")

    # Clean up pending
    del _PENDING_AUTH[pending_id]

    # Redirect back to client with code
    params = {"code": code}
    if state:
        params["state"] = state

    separator = "&" if "?" in redirect_uri else "?"
    # Use 302 to ensure GET redirect (307 would preserve POST method)
    return RedirectResponse(f"{redirect_uri}{separator}{urllib.parse.urlencode(params)}", status_code=302)


def _render_token_expired_page(pending_id: str, base_url: str) -> str:
    """
    Render a page that clears the expired/invalid token and shows login button.
    Does NOT auto-redirect to Auth0.
    """
    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Session Expired - Functory</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif;
            background: #fafafa;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
        }}
        .container {{ text-align: center; max-width: 400px; }}
        .login-card {{
            background: #fff;
            border-radius: 24px;
            border: 1px solid #e5e5e5;
            box-shadow: 0 20px 60px -15px rgba(0,0,0,0.08);
            padding: 40px 32px;
        }}
        .logo {{
            width: 56px;
            height: 56px;
            background: #000;
            border-radius: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0 auto 24px;
            box-shadow: 0 8px 30px -8px rgba(0,0,0,0.25);
        }}
        .logo svg {{ color: white; }}
        h1 {{
            font-size: 22px;
            font-weight: 600;
            color: #000;
            margin-bottom: 12px;
            letter-spacing: -0.02em;
        }}
        .subtitle {{
            font-size: 15px;
            color: #666;
            line-height: 1.5;
            margin-bottom: 32px;
        }}
        .btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 100%;
            height: 52px;
            background: #000;
            color: #fff;
            border: none;
            border-radius: 14px;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s ease;
            text-decoration: none;
            gap: 10px;
        }}
        .btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 12px 40px -8px rgba(0,0,0,0.4);
        }}
        .btn:active {{
            transform: translateY(0);
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="login-card">
            <div class="logo">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                    <path d="M2 17l10 5 10-5"/>
                    <path d="M2 12l10 5 10-5"/>
                </svg>
            </div>
            <h1>Session Expired</h1>
            <p class="subtitle">Your session has expired. Please sign in again to authorize Claude.</p>
            <a href="{base_url}/auth?mcp_pending={pending_id}" id="login-btn" class="btn">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/>
                    <polyline points="10 17 15 12 10 7"/>
                    <line x1="15" y1="12" x2="3" y2="12"/>
                </svg>
                Sign in with Functory
            </a>
        </div>
    </div>
    <script>
        (function() {{
            // Clear expired token
            localStorage.removeItem("jwt");
            localStorage.removeItem("apiKey");
            // Store pending ID for after login
            sessionStorage.setItem("mcp_pending_id", "{pending_id}");
        }})();
    </script>
</body>
</html>
"""


def _render_auth_check_page(pending_id: str, base_url: str) -> str:
    """
    Render a page that checks localStorage for JWT token and redirects accordingly.
    This runs client-side to access localStorage.
    If not logged in, shows a login button instead of auto-redirecting to Auth0.
    """
    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Authorize - Functory MCP</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif;
            background: #fafafa;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
        }}
        .container {{
            text-align: center;
            max-width: 400px;
        }}
        .spinner {{
            width: 48px;
            height: 48px;
            border: 3px solid #e5e5e5;
            border-top-color: #000;
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 24px;
        }}
        @keyframes spin {{
            to {{ transform: rotate(360deg); }}
        }}
        p {{
            color: #666;
            font-size: 15px;
        }}
        .login-card {{
            background: #fff;
            border-radius: 24px;
            border: 1px solid #e5e5e5;
            box-shadow: 0 20px 60px -15px rgba(0,0,0,0.08);
            padding: 40px 32px;
            display: none;
        }}
        .logo {{
            width: 56px;
            height: 56px;
            background: #000;
            border-radius: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0 auto 24px;
            box-shadow: 0 8px 30px -8px rgba(0,0,0,0.25);
        }}
        .logo svg {{ color: white; }}
        h1 {{
            font-size: 22px;
            font-weight: 600;
            color: #000;
            margin-bottom: 12px;
            letter-spacing: -0.02em;
        }}
        .subtitle {{
            font-size: 15px;
            color: #666;
            line-height: 1.5;
            margin-bottom: 32px;
        }}
        .btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 100%;
            height: 52px;
            background: #000;
            color: #fff;
            border: none;
            border-radius: 14px;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s ease;
            text-decoration: none;
            gap: 10px;
        }}
        .btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 12px 40px -8px rgba(0,0,0,0.4);
        }}
        .btn:active {{
            transform: translateY(0);
        }}
        .loading-state {{
            display: flex;
            flex-direction: column;
            align-items: center;
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- Loading state (shown initially while checking localStorage) -->
        <div class="loading-state" id="loading">
            <div class="spinner"></div>
            <p>Connecting to Functory...</p>
        </div>

        <!-- Login card (shown if user is not logged in) -->
        <div class="login-card" id="login-card">
            <div class="logo">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                    <path d="M2 17l10 5 10-5"/>
                    <path d="M2 12l10 5 10-5"/>
                </svg>
            </div>
            <h1>Connect to Functory</h1>
            <p class="subtitle">Sign in to authorize Claude to access your Functory tools and resources.</p>
            <a href="#" id="login-btn" class="btn">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/>
                    <polyline points="10 17 15 12 10 7"/>
                    <line x1="15" y1="12" x2="3" y2="12"/>
                </svg>
                Sign in with Functory
            </a>
        </div>
    </div>
    <script>
        (function() {{
            const pendingId = "{pending_id}";
            const baseUrl = "{base_url}";

            // Check if user has a JWT token in localStorage
            let jwt = localStorage.getItem("jwt");

            // Debug: log what we found
            console.log("[MCP Auth] Checking localStorage for jwt...");
            console.log("[MCP Auth] Raw JWT found:", jwt ? "Yes (" + jwt.length + " chars)" : "No");
            console.log("[MCP Auth] Current domain:", window.location.hostname);

            // Handle JSON.stringify'd tokens (frontend stores as JSON string)
            if (jwt && jwt.startsWith('"') && jwt.endsWith('"')) {{
                try {{
                    jwt = JSON.parse(jwt);
                    console.log("[MCP Auth] Parsed JSON-wrapped JWT");
                }} catch (e) {{
                    console.log("[MCP Auth] Failed to parse JWT as JSON:", e);
                }}
            }}

            if (jwt && jwt.length > 10) {{
                // User is logged in - go to consent page with token
                console.log("[MCP Auth] Redirecting to consent page...");
                window.location.href = baseUrl + "/mcp/oauth/consent?pending_id=" + pendingId + "&_ft=" + encodeURIComponent(jwt);
            }} else {{
                // User is NOT logged in - show login button (no auto-redirect)
                console.log("[MCP Auth] No token, showing login button...");
                document.getElementById("loading").style.display = "none";
                document.getElementById("login-card").style.display = "block";

                // Store the pending_id for after login
                sessionStorage.setItem("mcp_pending_id", pendingId);

                // Set up login button
                document.getElementById("login-btn").href = baseUrl + "/auth?mcp_pending=" + pendingId;
            }}
        }})();
    </script>
</body>
</html>
"""


def _auth_error_redirect(redirect_uri: str, error: str, description: str, state: Optional[str]) -> RedirectResponse:
    """Create error redirect for authorization endpoint."""
    params = {
        "error": error,
        "error_description": description,
    }
    if state:
        params["state"] = state
    separator = "&" if "?" in redirect_uri else "?"
    # Use 302 to ensure GET redirect
    return RedirectResponse(f"{redirect_uri}{separator}{urllib.parse.urlencode(params)}", status_code=302)


def _render_error_page(title: str, message: str, base_url: str) -> str:
    """Render an error page with Functory design."""
    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - Functory</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif;
            background: #fafafa;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
        }}
        .container {{
            max-width: 420px;
            width: 100%;
            text-align: center;
        }}
        .icon {{
            width: 64px;
            height: 64px;
            background: #000;
            border-radius: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0 auto 24px;
        }}
        .icon svg {{ color: white; }}
        h1 {{
            font-size: 24px;
            font-weight: 600;
            color: #000;
            margin-bottom: 12px;
            letter-spacing: -0.02em;
        }}
        p {{
            font-size: 16px;
            color: #666;
            line-height: 1.6;
            margin-bottom: 32px;
        }}
        .btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            height: 48px;
            padding: 0 32px;
            background: #000;
            color: #fff;
            border: none;
            border-radius: 12px;
            font-size: 15px;
            font-weight: 500;
            text-decoration: none;
            cursor: pointer;
            transition: transform 0.15s, box-shadow 0.15s;
        }}
        .btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 10px 40px -10px rgba(0,0,0,0.3);
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="icon">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="10"/>
                <line x1="12" y1="8" x2="12" y2="12"/>
                <line x1="12" y1="16" x2="12.01" y2="16"/>
            </svg>
        </div>
        <h1>{title}</h1>
        <p>{message}</p>
        <a href="{base_url}" class="btn">Go to Functory</a>
    </div>
</body>
</html>
"""


def _render_consent_page(pending_id: str, client_id: str, scopes: List[str], base_url: str, user: User) -> str:
    """Render the consent page with Functory's monochrome design."""

    # Format scopes nicely
    scope_descriptions = {
        "mcp:read": ("Read Access", "View your tools and resources"),
        "mcp:execute": ("Execute Tools", "Run tools on your behalf"),
        "mcp:write": ("Write Access", "Create and modify resources"),
        "mcp:admin": ("Admin Access", "Full administrative access"),
        "openid": ("OpenID", "Verify your identity"),
        "profile": ("Profile", "Access your profile information"),
        "email": ("Email", "Access your email address"),
    }

    scopes_html = ""
    for scope in scopes:
        name, desc = scope_descriptions.get(scope, (scope, "Access permission"))
        scopes_html += f'''
        <div class="scope-item">
            <div class="scope-check">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                    <polyline points="20 6 9 17 4 12"/>
                </svg>
            </div>
            <div class="scope-info">
                <span class="scope-name">{name}</span>
                <span class="scope-desc">{desc}</span>
            </div>
        </div>
        '''

    # Get user display name
    user_display = user.username or user.email.split('@')[0]
    user_email = user.email

    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Authorize - Functory MCP</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif;
            background: #fafafa;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
            -webkit-font-smoothing: antialiased;
        }}

        .card {{
            background: #fff;
            border-radius: 24px;
            border: 1px solid #e5e5e5;
            box-shadow: 0 20px 60px -15px rgba(0,0,0,0.08);
            max-width: 440px;
            width: 100%;
            overflow: hidden;
        }}

        .header {{
            padding: 32px 32px 24px;
            text-align: center;
            border-bottom: 1px solid #f0f0f0;
        }}

        .logo {{
            width: 56px;
            height: 56px;
            background: #000;
            border-radius: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0 auto 20px;
            box-shadow: 0 8px 30px -8px rgba(0,0,0,0.25);
        }}

        .logo svg {{ color: white; }}

        h1 {{
            font-size: 22px;
            font-weight: 600;
            color: #000;
            margin-bottom: 8px;
            letter-spacing: -0.02em;
        }}

        .subtitle {{
            font-size: 15px;
            color: #666;
            line-height: 1.5;
        }}

        .client-badge {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: #f5f5f5;
            padding: 6px 12px;
            border-radius: 20px;
            font-size: 13px;
            font-weight: 500;
            color: #333;
            margin-top: 16px;
        }}

        .client-badge svg {{ color: #666; }}

        .user-section {{
            padding: 20px 32px;
            background: #fafafa;
            border-bottom: 1px solid #f0f0f0;
            display: flex;
            align-items: center;
            gap: 12px;
        }}

        .user-avatar {{
            width: 40px;
            height: 40px;
            background: #000;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #fff;
            font-weight: 600;
            font-size: 16px;
        }}

        .user-info {{
            flex: 1;
        }}

        .user-name {{
            font-weight: 600;
            font-size: 15px;
            color: #000;
        }}

        .user-email {{
            font-size: 13px;
            color: #666;
        }}

        .user-badge {{
            font-size: 11px;
            font-weight: 500;
            color: #666;
            background: #e8e8e8;
            padding: 4px 8px;
            border-radius: 6px;
        }}

        .scopes-section {{
            padding: 24px 32px;
        }}

        .scopes-title {{
            font-size: 12px;
            font-weight: 600;
            color: #999;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 16px;
        }}

        .scope-item {{
            display: flex;
            align-items: flex-start;
            gap: 12px;
            padding: 12px 0;
            border-bottom: 1px solid #f5f5f5;
        }}

        .scope-item:last-child {{
            border-bottom: none;
        }}

        .scope-check {{
            width: 24px;
            height: 24px;
            background: #f0f0f0;
            border-radius: 6px;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}

        .scope-check svg {{ color: #000; }}

        .scope-info {{
            display: flex;
            flex-direction: column;
            gap: 2px;
        }}

        .scope-name {{
            font-weight: 500;
            font-size: 14px;
            color: #000;
        }}

        .scope-desc {{
            font-size: 13px;
            color: #666;
        }}

        .actions {{
            padding: 24px 32px 32px;
            display: flex;
            gap: 12px;
        }}

        .btn {{
            flex: 1;
            height: 52px;
            border: none;
            border-radius: 14px;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s ease;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
        }}

        .btn-deny {{
            background: #f5f5f5;
            color: #666;
            border: 1px solid #e5e5e5;
        }}

        .btn-deny:hover {{
            background: #eee;
            color: #333;
        }}

        .btn-approve {{
            background: #000;
            color: #fff;
            box-shadow: 0 8px 30px -8px rgba(0,0,0,0.35);
        }}

        .btn-approve:hover {{
            transform: translateY(-2px);
            box-shadow: 0 12px 40px -8px rgba(0,0,0,0.4);
        }}

        .btn-approve:active {{
            transform: translateY(0);
        }}

        .footer {{
            padding: 16px 32px;
            background: #fafafa;
            border-top: 1px solid #f0f0f0;
            text-align: center;
        }}

        .footer p {{
            font-size: 12px;
            color: #999;
            line-height: 1.5;
        }}

        .footer a {{
            color: #666;
            text-decoration: none;
        }}

        .footer a:hover {{
            color: #000;
        }}

        @media (max-width: 480px) {{
            body {{ padding: 16px; }}
            .card {{ border-radius: 20px; }}
            .header, .scopes-section, .actions {{ padding-left: 24px; padding-right: 24px; }}
            .user-section {{ padding-left: 24px; padding-right: 24px; }}
            .footer {{ padding-left: 24px; padding-right: 24px; }}
        }}
    </style>
</head>
<body>
    <div class="card">
        <div class="header">
            <div class="logo">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                    <path d="M2 17l10 5 10-5"/>
                    <path d="M2 12l10 5 10-5"/>
                </svg>
            </div>
            <h1>Authorize Connection</h1>
            <p class="subtitle">An application wants to connect to your Functory account</p>
            <div class="client-badge">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <rect x="3" y="3" width="18" height="18" rx="2"/>
                    <path d="M9 9h6v6H9z"/>
                </svg>
                {client_id}
            </div>
        </div>

        <div class="user-section">
            <div class="user-avatar">{user_display[0].upper()}</div>
            <div class="user-info">
                <div class="user-name">{user_display}</div>
                <div class="user-email">{user_email}</div>
            </div>
            <span class="user-badge">Logged in</span>
        </div>

        <div class="scopes-section">
            <div class="scopes-title">Permissions Requested</div>
            {scopes_html}
        </div>

        <form method="POST" action="/authorize">
            <input type="hidden" name="pending_id" value="{pending_id}">
            <input type="hidden" name="user_id" value="{user.id}">
            <div class="actions">
                <button type="submit" name="action" value="deny" class="btn btn-deny">
                    Deny
                </button>
                <button type="submit" name="action" value="approve" class="btn btn-approve">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                        <polyline points="20 6 9 17 4 12"/>
                    </svg>
                    Authorize
                </button>
            </div>
        </form>

        <div class="footer">
            <p>By authorizing, you allow this app to access your account as described above.<br>
            <a href="{base_url}/docs/mcp">Learn more about MCP</a></p>
        </div>
    </div>
</body>
</html>
"""


# ============================= Token Endpoint =============================


class TokenRequest(BaseModel):
    """Token request body."""
    grant_type: str
    code: Optional[str] = None
    redirect_uri: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    code_verifier: Optional[str] = None
    refresh_token: Optional[str] = None
    scope: Optional[str] = None


@router.post("/token")
async def token_endpoint(
    request: Request,
    grant_type: str = Form(...),
    code: Optional[str] = Form(None),
    redirect_uri: Optional[str] = Form(None),
    client_id: Optional[str] = Form(None),
    client_secret: Optional[str] = Form(None),
    code_verifier: Optional[str] = Form(None),
    refresh_token: Optional[str] = Form(None),
    scope: Optional[str] = Form(None),
    authorization: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_session),
):
    """
    OAuth 2.0 Token Endpoint.

    Supports:
    - authorization_code grant (with PKCE)
    - refresh_token grant
    """
    _cleanup_expired()

    # Extract client credentials from Basic auth if provided
    if authorization and authorization.startswith("Basic "):
        import base64
        try:
            decoded = base64.b64decode(authorization[6:]).decode("utf-8")
            if ":" in decoded:
                client_id, client_secret = decoded.split(":", 1)
        except Exception:
            pass

    if grant_type == "authorization_code":
        return await _handle_authorization_code_grant(
            code, redirect_uri, client_id, code_verifier, session
        )
    elif grant_type == "refresh_token":
        return await _handle_refresh_token_grant(refresh_token, client_id, scope, session)
    else:
        return JSONResponse(
            {"error": "unsupported_grant_type", "error_description": f"Grant type '{grant_type}' is not supported"},
            status_code=400,
        )


async def _handle_authorization_code_grant(
    code: Optional[str],
    redirect_uri: Optional[str],
    client_id: Optional[str],
    code_verifier: Optional[str],
    session: AsyncSession,
) -> JSONResponse:
    """Handle authorization_code grant type."""
    logger.info(f"[MCP OAuth] Token request: grant_type=authorization_code")
    logger.info(f"[MCP OAuth] Code (first 8 chars): {code[:8] if code else 'None'}...")
    logger.info(f"[MCP OAuth] redirect_uri: {redirect_uri}")
    logger.info(f"[MCP OAuth] client_id: {client_id}")

    if not code:
        return JSONResponse(
            {"error": "invalid_request", "error_description": "code is required"},
            status_code=400,
        )

    # Look up authorization code from database (also deletes it - one-time use)
    logger.info(f"[MCP OAuth] Looking up auth code in database...")
    auth_code = await token_store.get_auth_code_as_dict(session, code)
    logger.info(f"[MCP OAuth] Auth code lookup result: {'FOUND' if auth_code else 'NOT FOUND'}")
    if auth_code:
        logger.info(f"[MCP OAuth] Auth code details: client_id={auth_code.get('client_id')}, user_id={auth_code.get('user_id')}")

    if not auth_code:
        logger.warning(f"[MCP OAuth] Auth code not found or expired!")
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "Invalid or expired authorization code"},
            status_code=400,
        )

    # Verify redirect_uri matches
    if redirect_uri and redirect_uri != auth_code["redirect_uri"]:
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "redirect_uri mismatch"},
            status_code=400,
        )

    # Verify PKCE
    if not code_verifier:
        logger.warning(f"[MCP OAuth] PKCE: code_verifier is missing!")
        return JSONResponse(
            {"error": "invalid_request", "error_description": "code_verifier is required"},
            status_code=400,
        )

    stored_challenge = auth_code.get("code_challenge")
    challenge_method = auth_code.get("code_challenge_method", "S256")
    logger.info(f"[MCP OAuth] PKCE verification: method={challenge_method}")
    logger.info(f"[MCP OAuth] PKCE: code_verifier length={len(code_verifier) if code_verifier else 0}")
    logger.info(f"[MCP OAuth] PKCE: stored code_challenge={stored_challenge[:20] if stored_challenge else 'None'}...")

    if not stored_challenge:
        logger.warning(f"[MCP OAuth] PKCE: No code_challenge stored for this auth code!")
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "No code_challenge found for this authorization"},
            status_code=400,
        )

    if not _verify_pkce(code_verifier, stored_challenge, challenge_method):
        # Log the computed hash for debugging
        computed_hash = _hash_code_verifier(code_verifier)
        logger.warning(f"[MCP OAuth] PKCE verification FAILED!")
        logger.warning(f"[MCP OAuth] PKCE: Computed hash={computed_hash[:20]}..., Expected={stored_challenge[:20]}...")
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "PKCE verification failed"},
            status_code=400,
        )
    logger.info(f"[MCP OAuth] PKCE verification PASSED")

    # Generate tokens
    access_token = _generate_token()
    refresh_token = _generate_token()

    expires_in = MCP_OAUTH_CONFIG["access_token_lifetime"]

    # Store access token in database
    await token_store.store_access_token(
        session=session,
        token=access_token,
        client_id=auth_code["client_id"],
        user_id=auth_code["user_id"],
        scope=auth_code["scope"],
        expires_in=expires_in,
    )

    # Store refresh token in database
    await token_store.store_refresh_token(
        session=session,
        token=refresh_token,
        client_id=auth_code["client_id"],
        user_id=auth_code["user_id"],
        scope=auth_code["scope"],
        expires_in=MCP_OAUTH_CONFIG["refresh_token_lifetime"],
    )

    # Commit the transaction
    await session.commit()

    logger.info(f"[MCP OAuth] Token exchange SUCCESS for user_id={auth_code['user_id']}, client_id={auth_code['client_id']}")
    logger.info(f"[MCP OAuth] Access token generated (prefix): {access_token[:12]}...")

    return JSONResponse({
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "refresh_token": refresh_token,
        "scope": auth_code["scope"],
    })


async def _handle_refresh_token_grant(
    refresh_token: Optional[str],
    client_id: Optional[str],
    scope: Optional[str],
    session: AsyncSession,
) -> JSONResponse:
    """Handle refresh_token grant type."""
    if not refresh_token:
        return JSONResponse(
            {"error": "invalid_request", "error_description": "refresh_token is required"},
            status_code=400,
        )

    # Validate refresh token from database
    stored = await token_store.validate_refresh_token_as_dict(session, refresh_token)
    if not stored:
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "Invalid or expired refresh token"},
            status_code=400,
        )

    # Generate new access token
    access_token = _generate_token()
    expires_in = MCP_OAUTH_CONFIG["access_token_lifetime"]

    # Use requested scope if subset of original, otherwise use original
    final_scope = stored["scope"]
    if scope:
        requested = set(scope.split())
        original = set(stored["scope"].split())
        if requested.issubset(original):
            final_scope = scope

    # Store new access token in database
    await token_store.store_access_token(
        session=session,
        token=access_token,
        client_id=stored["client_id"],
        user_id=stored["user_id"],
        scope=final_scope,
        expires_in=expires_in,
    )

    # Commit the transaction
    await session.commit()

    return JSONResponse({
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "scope": final_scope,
    })


# ============================= Client Registration =============================


class ClientRegistrationRequest(BaseModel):
    """Dynamic client registration request."""
    client_name: str
    redirect_uris: List[str]
    grant_types: Optional[List[str]] = ["authorization_code", "refresh_token"]
    response_types: Optional[List[str]] = ["code"]
    token_endpoint_auth_method: Optional[str] = "none"


@router.post("/register")
async def register_client(
    request: Request,
    body: ClientRegistrationRequest,
    session: AsyncSession = Depends(get_session),
):
    """
    OAuth 2.0 Dynamic Client Registration (RFC 7591).

    Allows MCP clients to register themselves.
    """
    # Generate client credentials
    client_id = f"mcp_{secrets.token_hex(16)}"
    client_secret = secrets.token_urlsafe(32) if body.token_endpoint_auth_method != "none" else None
    client_secret_hash = hashlib.sha256(client_secret.encode()).hexdigest() if client_secret else None

    # Store client in database
    await token_store.store_registered_client(
        session=session,
        client_id=client_id,
        client_name=body.client_name,
        redirect_uris=body.redirect_uris,
        grant_types=body.grant_types or ["authorization_code", "refresh_token"],
        token_endpoint_auth_method=body.token_endpoint_auth_method or "none",
        client_secret_hash=client_secret_hash,
    )

    # Commit the transaction
    await session.commit()

    base_url = _get_base_url(request)

    response_data = {
        "client_id": client_id,
        "client_name": body.client_name,
        "redirect_uris": body.redirect_uris,
        "grant_types": body.grant_types,
        "response_types": body.response_types,
        "token_endpoint_auth_method": body.token_endpoint_auth_method,
        "registration_client_uri": f"{base_url}/register/{client_id}",
    }

    if client_secret:
        response_data["client_secret"] = client_secret
        response_data["client_secret_expires_at"] = 0  # Never expires

    return JSONResponse(response_data, status_code=201)


# ============================= Token Validation (for MCP auth) =============================


async def validate_mcp_token(session: AsyncSession, token: str) -> Optional[Dict[str, Any]]:
    """
    Validate an MCP OAuth token.

    Returns token info if valid, None if invalid or expired.

    Note: This function is now async and requires a database session.
    """
    _cleanup_expired()
    return await token_store.validate_access_token_as_dict(session, token)


# ============================= Token Revocation (RFC 7009) =============================


@router.post("/revoke")
async def revoke_token_endpoint(
    token: str = Form(...),
    token_type_hint: Optional[str] = Form(None),
    session: AsyncSession = Depends(get_session),
):
    """
    OAuth 2.0 Token Revocation (RFC 7009).

    Revokes an access token or refresh token.
    """
    await token_store.revoke_token(session, token)
    await session.commit()

    # RFC 7009: Always return 200, even if token was not found
    return Response(status_code=200)


# ============================= JWKS Endpoint (placeholder) =============================


@router.get("/.well-known/jwks.json")
async def jwks_endpoint():
    """
    JSON Web Key Set endpoint.

    For now, returns empty set since we use opaque tokens.
    """
    return JSONResponse({"keys": []})


# ============================= OAuth Diagnostic Endpoint =============================


@router.get("/mcp/oauth/debug")
async def oauth_debug(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """
    Debug endpoint to check OAuth system status.

    Returns diagnostic information about:
    - Database tables existence
    - Pending authorizations count
    - Recent token activity
    """
    from sqlalchemy import text

    base_url = _get_base_url(request)

    # Check database tables existence
    tables_status = {}
    for table_name in ['mcp_authorization_codes', 'mcp_access_tokens', 'mcp_refresh_tokens', 'mcp_registered_clients']:
        try:
            result = await session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
            count = result.scalar()
            tables_status[table_name] = {"exists": True, "count": count}
        except Exception as e:
            tables_status[table_name] = {"exists": False, "error": str(e)}

    # Count pending authorizations (in-memory)
    pending_count = len(_PENDING_AUTH)

    # Get recent auth code activity (last 10)
    recent_codes = []
    try:
        result = await session.execute(text("""
            SELECT code, client_id, created_at, expires_at
            FROM mcp_authorization_codes
            ORDER BY created_at DESC
            LIMIT 10
        """))
        for row in result.fetchall():
            try:
                recent_codes.append({
                    "code_prefix": (row[0][:8] + "...") if row[0] else None,
                    "client_id": row[1],
                    "created_at": row[2].isoformat() if row[2] else None,
                    "expires_at": row[3].isoformat() if row[3] else None,
                })
            except Exception as row_err:
                recent_codes.append({"error": f"Row parse error: {row_err}"})
    except Exception as e:
        recent_codes = [{"error": str(e)}]

    # Get recent access token activity (last 10)
    recent_tokens = []
    try:
        result = await session.execute(text("""
            SELECT token_prefix, client_id, user_id, created_at, expires_at, revoked_at
            FROM mcp_access_tokens
            ORDER BY created_at DESC
            LIMIT 10
        """))
        for row in result.fetchall():
            try:
                recent_tokens.append({
                    "token_prefix": row[0],
                    "client_id": row[1],
                    "user_id": (row[2][:8] + "...") if row[2] else None,
                    "created_at": row[3].isoformat() if row[3] else None,
                    "expires_at": row[4].isoformat() if row[4] else None,
                    "revoked": row[5] is not None,
                })
            except Exception as row_err:
                recent_tokens.append({"error": f"Row parse error: {row_err}"})
    except Exception as e:
        recent_tokens = [{"error": str(e)}]

    return JSONResponse({
        "status": "ok",
        "base_url": base_url,
        "endpoints": {
            "authorize": f"{base_url}/authorize",
            "token": f"{base_url}/token",
            "consent": f"{base_url}/mcp/oauth/consent",
            "well_known": f"{base_url}/.well-known/oauth-authorization-server",
        },
        "database_tables": tables_status,
        "pending_authorizations_in_memory": pending_count,
        "recent_auth_codes": recent_codes,
        "recent_access_tokens": recent_tokens,
        "known_clients": list(token_store.KNOWN_CLIENTS.keys()),
        "config": {
            "authorization_code_lifetime": MCP_OAUTH_CONFIG["authorization_code_lifetime"],
            "access_token_lifetime": MCP_OAUTH_CONFIG["access_token_lifetime"],
            "refresh_token_lifetime": MCP_OAUTH_CONFIG["refresh_token_lifetime"],
        },
    })
