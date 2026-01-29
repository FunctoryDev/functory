# main.py — API (marketplace + keys + runs + backgrond exec + per-user tokens)
# ---------------------------------------------------------------------------
# LANCER: uvicorn main:app --reload

from __future__ import annotations

import os
import re

from starlette.middleware.base import BaseHTTPMiddleware
import asyncio
from datetime import datetime
from typing import Any, Optional, Dict, List

import httpx
from fastapi import FastAPI, Depends, HTTPException, Header, BackgroundTasks, Query, Request, Response, Body
from fastapi.openapi.utils import get_openapi
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession
from jose import jwt, jwk
from jose.utils import base64url_decode
from sqlalchemy import func, select
from urllib.parse import urlencode, quote_plus

from apis.editor_api import router as editor_router
from apis.s3_api import router as s3_router, public_router as s3_public_router
from apis.gateway_api import router as gateway_router



from collections import deque
from fastapi.responses import JSONResponse

from services.publish_func import router as publish_router
from services.runs import router as runs_router
from services.admin import router as admin_router
from services.admin.waitlist import router as admin_waitlist_router
from services.feedback_api import router as feedback_router
from services.v0 import router as v0_router
from services.settings import router as settings_router
from services.settings import seed_initial_settings
from services.function_ideas_api import router as ideas_router
from services.my_ai_usage import router as my_ai_usage_router
from services.compute_tiers import router as compute_tiers_router


from services.public_functions_by_slug import router as router_public


try:
    from services.public_functions_by_slug import router_private  # type: ignore
except Exception:
    router_private = router_public


from services.functions_api import router as functions_router, my_functions_router
from services.catalog import router as catalog_router
from services.user_profiles import router as user_profiles_router
from services.favorites_api import router as favorites_router
from services.files import router as files_router
from services.model_caching_api import router as model_caching_router

from services.articles_api import router as articles_router
from services.stripe_api import router as stripe_router
from services.stripe_webhook import router as stripe_webhook_router

# SaaS
from services.saas.api import router as saas_api_router
from services.saas.stripe_api import router as saas_stripe_router, webhook_router as saas_webhook_router
from services.saas.runtime import router as saas_runtime_router

# MCP (Model Context Protocol)
from mcp.api import router as mcp_router
from mcp.websocket import router as mcp_ws_router
from mcp.oauth import router as mcp_oauth_router

# GitHub Import (Claude CLI)
from apis.github_import_api import router as github_import_router

# Claude Assist (Admin AI assistant for editor)
from apis.claude_assist_api import router as claude_assist_router

# Deploy API (CLI/SDK deploy endpoint)
from services.deploy_api import router as deploy_api_router

# ===== Import des blocs extraits =====
from core import (
    SETTINGS, UTC, utcnow,
    Base, engine, SessionLocal, get_session,
    Tenant, User, ApiKey, Run, UsageLedger, RevokedToken, TokenTransaction,
    Function, FunctionExample, FunctionVersion,
    Visibility, _normalize_visibility_db_to_api, _is_public,
    month_window, used_seconds_this_month, check_quota, seconds_between,
    tokens_balance, tokens_cost_for_seconds, ensure_expected_tokens, charge_run_tokens_if_needed,
    hash_password, verify_password, jwt_create, jwt_decode,
    dep_api_key, dep_jwt_user, dep_admin, dep_optional_jwt_user,
    latest_version_for_function, _count_examples, latest_in_list,
    _oidc_metadata, _oidc_jwks, _pkce_pair, _b64url_no_pad, _aud_ok,
    WM_WS, WM_BASE, WM_TOK,
    create_browser_api_key, get_active_browser_key,
    encrypt_full_api_key, decrypt_full_api_key,
    AnonIpAllowance, DemoToken, hash_ip, hash_ua,
    ComputeTier,
)
from schemas.main import (
    TokenOut, MeOut, ApiKeyOut, ApiKeyCreateIn, RunRequest, RunOut, RunStatusOut,
    Manifest, FunctionCreateIn, FunctionOut, VersionPublishIn, FunctionVersionOut,
    FunctionExampleIn, FunctionExampleOut, VisibilityUpdateIn, FunctionQueryOut,
    FunctionRunIn, DevWindmillRunIn, DevWindmillRunOut,
    TokenBalanceOut, TokenTxnOut, AdminGrantTokensIn,
    DevWindmillPreviewIn, DevWindmillPreviewOut,
    DevWindmillResultOut, DevWindmillPreviewAndWaitIn
)

from typing import Optional, Any, List
from fastapi import Query, HTTPException, Depends, BackgroundTasks
from sqlalchemy import select

# ============================= APP / MIDDLEWARE ===============================

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Remplace l'ancien on_event("startup")
    async with engine.begin() as conn:
        # Hot-reload: s'assurer que le module est bien importé avant create_all
        try:
            import importlib
            import schemas.runs_table as _rt
            importlib.reload(_rt)
            import waitlist as _wl
            importlib.reload(_wl)
        except Exception:
            pass
        await conn.run_sync(Base.metadata.create_all)

    # Start trending cache scheduler (runs at midnight + on startup if stale)
    from services.catalog import start_trending_scheduler, stop_trending_scheduler
    await start_trending_scheduler()

    yield

    # Shutdown: stop the trending scheduler
    await stop_trending_scheduler()

app = FastAPI(
    title=f"{SETTINGS.service_name} — API",
    lifespan=lifespan,
    docs_url="/api-docs",  # Move Swagger UI from /docs to /api-docs to free /docs/* for frontend
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_origins=[o.strip() for o in (SETTINGS.cors_allow_origins or "").split(",") if o.strip()],
    allow_credentials=False,   # ← en dev, pas de cookies → False simplifie
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

from fastapi.openapi.utils import get_openapi

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    # Supprimer les serveurs
    openapi_schema.pop("servers", None)
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

DEBUG_ERRORS = os.getenv("DEBUG_ERRORS", "1") not in ("0", "false", "False")
ERROR_BUFFER = deque(maxlen=200)  # dernières erreurs en mémoire vive
@app.middleware("http")
async def reqid_and_error_json(request: Request, call_next):
    import uuid, traceback
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:8]
    request.state.request_id = rid

    try:
        resp = await call_next(request)
    except Exception as e:
        tb = traceback.format_exc()
        # garde une trace en mémoire + log console
        entry = {
            "id": rid,
            "time": utcnow().isoformat(),
            "method": request.method,
            "path": str(request.url.path),
            "query": str(request.url.query),
            "error": repr(e),
            "traceback": tb,
        }
        ERROR_BUFFER.appendleft(entry)
        print(f"[ERR {rid}] {repr(e)}\n{tb}", flush=True)

        payload = {"error": "internal_error", "message": "Unexpected error", "request_id": rid}
        # ne montre les détails QUE si DEBUG + header X-Debug: 1
        if DEBUG_ERRORS and request.headers.get("x-debug") == "1":
            payload["detail"] = {"exception": repr(e), "traceback": tb}
        return JSONResponse(status_code=500, content=payload)

    # propage l'ID côté client
    resp.headers["X-Request-Id"] = rid
    return resp

@app.get("/__debug/errors", include_in_schema=False)
async def list_last_errors():
    """Liste les dernières erreurs (pas besoin de JWT)."""
    # on masque le traceback si DEBUG_ERRORS=0
    out = []
    for it in list(ERROR_BUFFER):
        o = {k: it[k] for k in ("id","time","method","path","query","error")}
        if DEBUG_ERRORS:
            o["traceback"] = it.get("traceback")
        out.append(o)
    return {"errors": out}

@app.get("/__debug/errors/{rid}", include_in_schema=False)
async def get_one_error(rid: str):
    for it in ERROR_BUFFER:
        if it["id"] == rid:
            o = dict(it)
            if not DEBUG_ERRORS:
                o.pop("traceback", None)
            return o
    return JSONResponse(status_code=404, content={"error": "not_found", "request_id": rid})

@app.get("/__debug/echo", include_in_schema=False)
async def echo_headers(request: Request):
    """Utile pour voir les headers envoyés par ton front (Authorization, X-Debug, etc.)."""
    return {
        "method": request.method,
        "path": str(request.url.path),
        "query": str(request.url.query),
        "headers": {k.decode(): v.decode() for k, v in request.scope.get("headers", [])},
    }

@app.get("/__debug/crash", include_in_schema=False)
def crash():
    raise RuntimeError("demo crash")


API_PREFIX_RAW = os.getenv("API_PREFIX", "").strip()
# Normalise: "", ou "/api" (sans slash final, avec slash initial)
API_PREFIX = ("/" + API_PREFIX_RAW.strip("/")) if API_PREFIX_RAW else ""

# --- Helpers URL publiques (respectent X-Forwarded-*) ------------------------
from fastapi import Request  # déjà importé plus haut
def _public_base_url(request: Request) -> str:
    xfproto = request.headers.get("x-forwarded-proto")
    xfhost  = request.headers.get("x-forwarded-host")
    if xfproto and xfhost:
        return f"{xfproto}://{xfhost}".rstrip("/")
    # fallback: FastAPI base_url (inclut schéma+host)
    return str(request.base_url).rstrip("/")

def _effective_oidc_redirect_uri(request: Request) -> str:
    # construit l’URL publique exacte de /auth/oidc/callback en tenant compte de API_PREFIX
    base = _public_base_url(request)
    seg  = API_PREFIX or ""
    return f"{base}{seg}/auth/oidc/callback"

if API_PREFIX:
    SEG = API_PREFIX  # ex: "/api"
    class _DuplicateUnderPrefix(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            path = request.scope.get("path") or ""
            # Ne touche que /api ou /api/...
            if path == SEG or path.startswith(SEG + "/"):
                # Pour url_for/docs
                request.scope["root_path"] = SEG
                # Strip du préfixe en gardant un slash de tête
                new_path = path[len(SEG):]  # ex: "/waitlist/status" ou "" si "/api"
                if not new_path.startswith("/"):
                    new_path = "/" + new_path
                request.scope["path"] = new_path or "/"
            return await call_next(request)

    app.add_middleware(_DuplicateUnderPrefix)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in SETTINGS.cors_allow_origins.split(",") if o.strip()],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Catch-all preflight fallback: renvoie 204 pour toute route non gérée par CORS
@app.options("/{path:path}", include_in_schema=False)
async def any_preflight_options(path: str):
    return Response(status_code=204)

# ============================= STARTUP ========================================

# (Startup via lifespan ci-dessus)

# ============================= HELPERS ========================================

def _normalize_keywords(xs) -> list[str]:
    """Nettoie/normalise une liste de mots-clefs (lowercase, trim, uniques, non vides)."""
    if not xs:
        return []
    out: list[str] = []
    for x in xs:
        if not isinstance(x, str):
            continue
        s = x.strip().lower()
        if not s:
            continue
        if s not in out:
            out.append(s)
    return out

def _normalize_username_value(s: str) -> str:
    import re
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s[:64]

def _ensure_publish_metadata(f: Function):
    """Vérifie que la fonction possède description + ≥1 mot-clé avant publication/monétisation."""
    desc_ok = bool((f.description or "").strip())
    kw_ok = bool(f.keywords and isinstance(f.keywords, list) and any(str(k).strip() for k in f.keywords))
    if not (desc_ok and kw_ok):
        raise HTTPException(
            400,
            "Metadata manquantes: vous devez définir une 'description' et au moins un 'mot-clé' sur la fonction avant de publier."
        )


async def _simulate_job(run_id: str, expected_seconds: int | None):
    """Simulateur de job local (utilisé par /run pour démo/placeholder)."""
    await asyncio.sleep(0.3)
    async with SessionLocal() as s:
        r = await s.get(Run, run_id)
        if not r:
            return
        r.started_at = utcnow()
        r.status = "running"
        await s.commit()

    dur = int(expected_seconds or 5)
    await asyncio.sleep(max(1, min(dur, 30)))

    async with SessionLocal() as s:
        r = await s.get(Run, run_id)
        if not r:
            return
        r.finished_at = utcnow()
        r.status = "completed"
        secs = seconds_between(r.started_at, r.finished_at)
        if secs > 0:
            entry = UsageLedger(
                tenant_id=r.tenant_id,
                api_key_id=r.api_key_id,
                run_id=r.id,
                seconds=secs,
                note=r.status,
            )
            r.billed_seconds = secs
            s.add(entry)
        await s.commit()
        # Débit tokens (si applicable)
        await charge_run_tokens_if_needed(s, r)

# ============================= RBAC (import) =====================
from rbac import require, router as rbac_router

# (optionnel) petite route debug: /me/permissions
app.include_router(rbac_router)


# ============================= AUTH / UTILISATEURS ============================

@app.post("/auth/dev-bootstrap", include_in_schema=False)
async def dev_bootstrap(session: SessionLocal = Depends(get_session)):
    t = (await session.execute(select(Tenant))).scalars().first()
    if t:
        return {"status": "ok"}
    t = Tenant(name="Default")
    session.add(t)
    await session.flush()
    u = User(tenant_id=t.id, email="admin@example.com", password_hash=hash_password("admin"), is_admin=True)
    session.add(u)
    await session.commit()
    return {"tenant": t.id, "user": u.id, "email": u.email, "password": "admin"}

@app.post("/auth/logout")
async def logout(
    response: Response,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    token: Optional[str] = Body(default=None),  # fallback si pas d'en-tête
    session: SessionLocal = Depends(get_session),
):
    # Toujours supprimer le cookie local (utile pour RP-logout plus tard)
    response.delete_cookie("oidc_id_token_hint")
    # Récupère le JWT à révoquer (header ou body)
    raw = None
    if authorization and authorization.lower().startswith("bearer "):
        raw = authorization.split(" ", 1)[1].strip()
    elif token:
        raw = token.strip()
    if not raw:
        return {"status": "ok"}
    try:
        claims = jwt_decode(raw)
    except Exception as e:
        raise HTTPException(401, f"Invalid or expired token: {e}")
    jti = claims.get("jti")
    if not jti:
        return {"status": "ok"}
    existing = await session.get(RevokedToken, jti)
    if not existing:
        exp_dt = datetime.fromtimestamp(int(claims.get("exp")), tz=UTC) if claims.get("exp") else None
        rec = RevokedToken(jti=jti, user_id=claims.get("sub"), expires_at=exp_dt)
        session.add(rec)
        await session.commit()
    return {"status": "ok"}

@app.get("/auth/oidc/logout", include_in_schema=False)
async def oidc_logout(request: Request, redirect: Optional[str] = None):
    if not SETTINGS.oidc_enabled:
        raise HTTPException(404, "OIDC désactivé")
    md = await _oidc_metadata()
    endp = md.get("end_session_endpoint")
    # Paramètres pour RP-initiated logout
    params: Dict[str, str] = {}
    if redirect:
        params["post_logout_redirect_uri"] = redirect
    # Transmet l'id_token_hint si on l'a
    idh = request.cookies.get("oidc_id_token_hint")
    if idh:
        params["id_token_hint"] = idh
    if SETTINGS.oidc_client_id:
        params["client_id"] = SETTINGS.oidc_client_id
    if not endp:
        resp = RedirectResponse(url=redirect or "/")
        resp.delete_cookie("oidc_id_token_hint")
        return resp
    url = endp + (("?" + urlencode(params)) if params else "")
    resp = RedirectResponse(url)
    # Nettoyage local du cookie
    resp.delete_cookie("oidc_id_token_hint")
    return resp

@app.post("/auth/login", response_model=TokenOut)
async def login(data: OAuth2PasswordRequestForm = Depends(), session: SessionLocal = Depends(get_session)):
    u = (await session.execute(select(User).where(User.email == data.username.lower()))).scalars().first()
    if not u or not verify_password(data.password, u.password_hash):
        raise HTTPException(401, "Invalid credentials")
    token = jwt_create(u.id, u.tenant_id, bool(u.is_admin))
    return TokenOut(access_token=token)

from datetime import timedelta

@app.post("/demo/claim")
async def demo_claim(request: Request, session: SessionLocal = Depends(get_session)):
    """
    Accorde un 'demo token' persistant pour exécutions publiques sans login.
    Politique: plafond all-time par IP (SETTINGS.demo_ip_total_cap_tokens).
    Retourne un token (UUID) stockable en localStorage côté front.
    """
    ip = request.client.host or "unknown"
    ua = request.headers.get("user-agent") or ""
    ip_h = hash_ip(ip)
    ua_h = hash_ua(ua)

    # 1) lock "ip allowance" et calcul du reste autorisé
    ip_row = (await session.execute(
        select(AnonIpAllowance).where(AnonIpAllowance.ip_hash == ip_h).with_for_update(of=AnonIpAllowance)
    )).scalars().first()

    if not ip_row:
        ip_row = AnonIpAllowance(
            ip_hash=ip_h,
            granted_tokens_total=0,
            claims_count=0,
            first_claim_at=utcnow(),
            last_claim_at=None,
            last_seen_at=utcnow(),
        )
        session.add(ip_row)
        await session.flush()
    else:
        ip_row.last_seen_at = utcnow()

    cap = int(SETTINGS.demo_ip_total_cap_tokens or 0)
    already = int(ip_row.granted_tokens_total or 0)
    remaining = max(0, cap - already)
    if remaining <= 0:
        raise HTTPException(status_code=403, detail="Demo tokens already granted for this IP.")

    grant = min(int(SETTINGS.demo_claim_grant_tokens or 0), remaining)
    if grant <= 0:
        raise HTTPException(status_code=403, detail="No demo tokens left for this IP.")

    # 2) créer le DemoToken avec TTL
    ttl_days = max(1, int(SETTINGS.demo_token_ttl_days or 30))
    tok = DemoToken(
        ip_hash=ip_h,
        ua_hash=ua_h,
        tokens_left=grant,
        tokens_granted=grant,
        expires_at=utcnow() + timedelta(days=ttl_days),
    )
    session.add(tok)

    # 3) mettre à jour l'IP allowance
    ip_row.granted_tokens_total = already + grant
    ip_row.claims_count = int(ip_row.claims_count or 0) + 1
    ip_row.last_claim_at = utcnow()

    await session.commit()
    return {
        "demo_token": tok.id,
        "tokens_left": tok.tokens_left,
        "ip_granted_total": ip_row.granted_tokens_total,
        "ip_cap": cap,
        "expires_at": tok.expires_at.isoformat() if tok.expires_at else None,
    }

@app.get("/me", response_model=MeOut)
async def me(current: User = Depends(dep_jwt_user)):
    return MeOut(user_id=current.id, tenant_id=current.tenant_id, email=current.email, is_admin=current.is_admin)

@app.get("/me/profile")
async def me_profile(current: User = Depends(dep_jwt_user)):
    return {
        "user_id": current.id,
        "tenant_id": current.tenant_id,
        "email": current.email,
        "is_admin": current.is_admin,
        "username": current.username,
        "username_updated_at": current.username_updated_at.isoformat() if current.username_updated_at else None,
    }

@app.post("/me/username")
async def set_my_username(
    data: Dict[str, Any] = Body(...),
    current: User = Depends(dep_jwt_user),
    session: SessionLocal = Depends(get_session),
):
    desired_raw = str((data or {}).get("username") or "")
    desired = _normalize_username_value(desired_raw)
    if len(desired) < 3:
        raise HTTPException(400, "Username trop court (min 3).")

    # Unicité côté DB (autre user)
    exists = await session.scalar(
        select(User.id).where(User.username == desired, User.id != current.id)
    )
    if exists:
        raise HTTPException(409, "Username déjà pris.")

    current.username = desired
    current.username_updated_at = utcnow()
    await session.commit()
    return {
        "ok": True,
        "username": current.username,
        "username_updated_at": current.username_updated_at.isoformat(),
    }

@app.get("/usernames/availability")
async def username_availability(
    username: str = Query(..., min_length=1, description="Username à tester"),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: SessionLocal = Depends(get_session),
):
    raw = (username or "").strip()
    normalized = _normalize_username_value(raw)

    # Règles simples (aligne-toi avec /me/username)
    MIN_LEN = 3
    if len(normalized) < MIN_LEN:
        return {
            "available": False,
            "normalized": normalized,
            "reason": "too_short",
            "min_length": MIN_LEN,
        }

    RESERVED = {
        "admin","root","support","api","docs","login","logout","me",
        "pricing","about","health","healthz","waitlist","static","assets"
    }
    if normalized in RESERVED:
        return {"available": False, "normalized": normalized, "reason": "reserved"}

    # Conflit avec un autre utilisateur (on ignore soi-même si authentifié)
    conds = [User.username == normalized]
    if current:
        conds.append(User.id != current.id)
    exists = await session.scalar(select(User.id).where(*conds))

    if exists:
        # petites suggestions (facultatif)
        suggestions = []
        base = normalized or "user"
        # essaie quelques suffixes courts tant qu’on n’a pas 5 propositions
        for suffix in ("_1","_2","_3","_7","_42","_99"):
            cand = (base + suffix)[:64]
            conds2 = [User.username == cand]
            if current:
                conds2.append(User.id != current.id)
            clash = await session.scalar(select(User.id).where(*conds2))
            if not clash and cand not in suggestions:
                suggestions.append(cand)
            if len(suggestions) >= 5:
                break

        return {"available": False, "normalized": normalized, "reason": "taken", "suggestions": suggestions}

    return {"available": True, "normalized": normalized, "reason": "ok"}

def _oidc_start_absolute(request: Request, email: str) -> str:
    base_api = _public_base_url(request).rstrip("/")
    seg = (os.getenv("API_PREFIX", "").strip("/"))
    if seg:
        seg = "/" + seg
    params = {
        "redirect": _login_redirect_url(request),
        "prompt": "login",
        "max_age": "0",
        "login_hint": email,
    }
    return f"{base_api}{seg}/auth/oidc/start?{urlencode(params)}"

@app.get("/auth/oidc/start", include_in_schema=False)
async def oidc_start(
    request: Request,
    redirect: Optional[str] = None,
    prompt: Optional[str] = None,
    max_age: Optional[int] = None,
    login_hint: Optional[str] = None,
):
    if not SETTINGS.oidc_enabled:
        raise HTTPException(404, "OIDC désactivé")
    if not (SETTINGS.oidc_issuer and SETTINGS.oidc_client_id):
        raise HTTPException(500, "OIDC incomplet (ISSUER/CLIENT_ID)")

    # === Découverte OIDC protégée + validation de l'endpoint d'auth ==========
    try:
        md = await _oidc_metadata()
        auth_ep = md.get("authorization_endpoint")
        if not auth_ep:
            raise RuntimeError(f"OIDC metadata missing 'authorization_endpoint' (keys={list(md.keys())})")
        try:
            print(f"[OIDC] discovery ok issuer='{SETTINGS.oidc_issuer}' auth_ep='{auth_ep}'", flush=True)
        except Exception:
            pass
    except Exception as e:
        # Message actionnable au lieu d'un 500 opaque
        raise HTTPException(502, f"OIDC discovery failed for issuer '{SETTINGS.oidc_issuer}': {e}")

    verifier, challenge = _pkce_pair()
    nonce = _b64url_no_pad(os.urandom(32))

    # 🔒 scopes: assure openid/profile/email
    raw = [s for s in re.split(r"[,\s]+", (SETTINGS.oidc_scopes or "").strip()) if s]
    must = ["openid", "profile", "email"]
    scope_list: list[str] = []
    for s in [*raw, *must]:
        if s and s not in scope_list:
            scope_list.append(s)
    scope_str = " ".join(scope_list)

    # State signé: nonce/verifier + redirection finale
    st = {
        "nonce": nonce,
        "verifier": verifier,
        "redir": redirect or "",
        "iat": int(datetime.now(tz=UTC).timestamp()),
    }
    state = jwt.encode(st, SETTINGS.jwt_secret, algorithm="HS256")

    # redirect_uri effectif (prend API_PREFIX en compte)
    computed_redirect_uri = _effective_oidc_redirect_uri(request)
    # Si une valeur est fournie en config, on l’utilise, mais on loggue un mismatch utile
    redirect_uri = (SETTINGS.oidc_redirect_uri or "").strip() or computed_redirect_uri
    if SETTINGS.oidc_redirect_uri and SETTINGS.oidc_redirect_uri != computed_redirect_uri:
        try:
            print(
                f"[OIDC] redirect_uri config='{SETTINGS.oidc_redirect_uri}' "
                f"!= computed='{computed_redirect_uri}' (API_PREFIX='{API_PREFIX}')",
                flush=True
            )
        except Exception:
            pass

    params = {
        "client_id": SETTINGS.oidc_client_id,
        "response_type": "code",
        "scope": scope_str,
        "redirect_uri": redirect_uri,
        "state": state,
        "nonce": nonce,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
    }
    if prompt:
        params["prompt"] = prompt
    if max_age is not None:
        params["max_age"] = str(int(max_age))

    # NEW: ne propage PAS login_hint sauf si on l'autorise explicitement
    ALLOW = os.getenv("OIDC_ALLOW_LOGIN_HINT", "0").lower() not in ("0", "false", "no")
    if login_hint and ALLOW:
        params["login_hint"] = login_hint

    url = auth_ep + "?" + urlencode(params)
    return RedirectResponse(url)


@app.get("/__debug/oidc", include_in_schema=False)
async def oidc_debug(request: Request):
    computed_redirect = _effective_oidc_redirect_uri(request)
    return {
        "issuer": SETTINGS.oidc_issuer,
        "client_id": SETTINGS.oidc_client_id,
        "scopes": SETTINGS.oidc_scopes,
        "api_prefix": os.getenv("API_PREFIX", ""),
        "computed_redirect_uri": computed_redirect,
        "env_redirect_uri": (SETTINGS.oidc_redirect_uri or None),
    }

@app.get("/auth/oidc/callback", include_in_schema=False)
async def oidc_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    request: Request = None,
    response: Response = None,
    session: SessionLocal = Depends(get_session),
):
    if not SETTINGS.oidc_enabled:
        raise HTTPException(404, "OIDC désactivé")
    if not code or not state:
        raise HTTPException(400, "Paramètres manquants")

    try:
        st = jwt.decode(state, SETTINGS.jwt_secret, algorithms=["HS256"])
    except Exception:
        raise HTTPException(400, "state invalide")

    code_verifier = st.get("verifier")
    nonce = st.get("nonce")
    final_redirect = st.get("redir") or ""

    md = await _oidc_metadata()
    # redirect_uri doit être EXACTEMENT le même que celui utilisé à /start
    computed_redirect_uri = _effective_oidc_redirect_uri(request)
    redirect_uri = (SETTINGS.oidc_redirect_uri or "").strip() or computed_redirect_uri
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "client_id": SETTINGS.oidc_client_id,
        "code_verifier": code_verifier,
    }
    auth = (SETTINGS.oidc_client_id, SETTINGS.oidc_client_secret) if SETTINGS.oidc_client_secret else None

    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(md["token_endpoint"], data=data, auth=auth)
        try:
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise HTTPException(e.response.status_code, f"OIDC token error: {e.response.text}")
        tokens = r.json()

    id_token = tokens.get("id_token")
    access_token = tokens.get("access_token")

    # Debug safe: n’affiche que les clés et la présence des jetons
    try:
        print(
            "OIDC TOKENS -> "
            f"keys={list(tokens.keys())} "
            f"id_token={bool(id_token)} access_token={bool(access_token)}",
            flush=True,
        )
    except Exception:
        pass

    claims: Optional[dict] = None
    info: Optional[dict] = None
    at_claims: Optional[dict] = None
    email: Optional[str] = None
    sub: Optional[str] = None
    issuer = SETTINGS.oidc_issuer

    def _maybe_email(x):
        try:
            return x if (isinstance(x, str) and "@" in x) else None
        except Exception:
            return None

    # ---- 1) Valider / lire l'ID Token si présent ----------------------------
    if id_token:
        headers = jwt.get_unverified_header(id_token)
        kid = headers.get("kid")
        alg = headers.get("alg", "RS256")
        jwks = await _oidc_jwks()
        key = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
        if not key:
            raise HTTPException(401, "Clé JWKS introuvable")
        public_key = jwk.construct(key, algorithm=alg)
        signing_input, encoded_sig = id_token.rsplit(".", 1)
        decoded_sig = base64url_decode(encoded_sig.encode())
        if not public_key.verify(signing_input.encode(), decoded_sig):
            raise HTTPException(401, "Signature id_token invalide")

        claims = jwt.get_unverified_claims(id_token)

        # Validations essentielles
        if (claims.get("iss", "") or "").rstrip("/") != (issuer or "").rstrip("/"):
            raise HTTPException(401, "Issuer id_token invalide")
        aud = claims.get("aud")
        if not (aud and _aud_ok(aud, SETTINGS.oidc_client_id)):
            raise HTTPException(401, "Audience id_token invalide")
        if "exp" in claims and datetime.now(tz=UTC).timestamp() > float(claims["exp"]):
            raise HTTPException(401, "id_token expiré")
        if nonce and claims.get("nonce") != nonce:
            raise HTTPException(401, "Nonce id_token invalide")

    # ---- 2) /userinfo si dispo (complète les claims) ------------------------
    if access_token and md.get("userinfo_endpoint"):
        async with httpx.AsyncClient(timeout=15) as c:
            ur = await c.get(md["userinfo_endpoint"], headers={"Authorization": f"Bearer {access_token}"})
            if ur.status_code == 200:
                try:
                    info = ur.json()
                except Exception:
                    info = None
            else:
                try:
                    print(
                        f"OIDC /userinfo status={ur.status_code} "
                        f"ct={ur.headers.get('content-type')} "
                        f"body={(ur.text or '')[:200]}",
                        flush=True,
                    )
                except Exception:
                    pass

    # ---- 3) Fallback: décoder l'access_token (JWT non vérifié) -------------
    # Utile avec Azure/Keycloak quand pas d'id_token ou pas d'email dans id_token
    if access_token and (not claims or not ((claims.get("email")) or (claims.get("sub")))):
        try:
            at_claims = jwt.get_unverified_claims(access_token)
        except Exception:
            at_claims = None

    # ---- 4) Fusion + fallbacks sans écrasement ultérieur --------------------
    c = claims or {}
    u = info or {}
    a = at_claims or {}

    email = (
        c.get("email") or u.get("email") or a.get("email")
        or _maybe_email(c.get("preferred_username")) or _maybe_email(u.get("preferred_username")) or _maybe_email(a.get("preferred_username"))
        or _maybe_email(c.get("upn")) or _maybe_email(u.get("upn")) or _maybe_email(a.get("upn"))
    )
    sub = (
        c.get("sub") or u.get("sub") or a.get("sub")
        or c.get("oid") or u.get("oid") or a.get("oid")
        or c.get("id") or u.get("id") or a.get("id")
        or c.get("user_id") or u.get("user_id") or a.get("user_id")
    )

    # Log de debug sûr (clés uniquement)
    try:
        print(
            "OIDC DEBUG -> "
            f"id_token_present={bool(id_token)} "
            f"claims_keys={list(c.keys()) if isinstance(c, dict) else None} "
            f"userinfo_keys={list(u.keys()) if isinstance(u, dict) else None} "
            f"access_token_claims_keys={list(a.keys()) if isinstance(a, dict) else None}",
            flush=True,
        )
    except Exception:
        pass

    if not email or not sub:
        # message actionnable: pointer les scopes manquants éventuels
        scopes = [s for s in (SETTINGS.oidc_scopes or "").split() if s]
        required = {"openid", "profile", "email"}
        missing = [s for s in sorted(required) if s not in scopes]
        hint = f" (scopes manquants: {', '.join(missing)})" if missing else ""
        raise HTTPException(400, f"OIDC: email ou sub manquants{hint}. Vérifie OIDC_SCOPES et la config de l'IdP (id_token ou /userinfo).")

    # ---- 5) Lier / créer l'utilisateur --------------------------------------
    u_db: User | None = (await session.execute(
        select(User).where(User.oidc_provider == issuer, User.oidc_sub == sub)
    )).scalars().first()

    if not u_db:
        u_db = (await session.execute(select(User).where(User.email == email.lower()))).scalars().first()
        if not u_db:
            t = (await session.execute(select(Tenant).where(Tenant.name == email.lower()))).scalars().first()
            if not t:
                t = Tenant(name=email.lower())
                session.add(t)
                await session.flush()

            # === Génération automatique d'un username temporaire, unique ===
            import re, secrets  # OK d'importer ces libs ici (ne masquent rien)

            async def _generate_unique_username(sess, email: str) -> str:
                local = email.split("@")[0].lower()
                base = re.sub(r"[^a-z0-9_]", "_", local)
                base = re.sub(r"_+", "_", base).strip("_")[:12] or "user"
                # Essaye quelques candidats courts; vérifie l'unicité en DB
                for _ in range(8):
                    candidate = f"{base}_{secrets.token_hex(2)}"  # 4 hex chars
                    exists = await sess.scalar(select(User.id).where(User.username == candidate))
                    if not exists:
                        return candidate
                # Fallback ultra improbable : suffixe un peu plus long
                return f"{base}_{secrets.token_hex(3)}"

            username = await _generate_unique_username(session, email)

            u_db = User(
                tenant_id=t.id,
                email=email.lower(),
                username=username,
                username_updated_at=None,  # jamais modifié (parfait pour détecter "temp")
                password_hash=hash_password(jwt.encode({"rnd": "x"}, "x", algorithm="HS256")),  # placeholder
                is_admin=False,
                is_active=True,
            )
            session.add(u_db)
            await session.flush()

            # Bonus d'inscription
            session.add(TokenTransaction(
                tenant_id=t.id, user_id=u_db.id, api_key_id=None, run_id=None,
                kind="credit", amount=10000000, note="signup bonus"
            ))

            # 👉 Seed des réglages par défaut selon la provenance (une seule fois)
            try:
                # Cherche une 'locale' et une 'zoneinfo' dans les différentes sources
                guessed_locale = (
                    (claims or {}).get("locale")
                    or (info or {}).get("locale")
                    or (at_claims or {}).get("locale")
                )
                guessed_zoneinfo = (
                    (claims or {}).get("zoneinfo")
                    or (info or {}).get("zoneinfo")
                    or (at_claims or {}).get("zoneinfo")
                )
                await seed_initial_settings(
                    session, u_db,
                    request=request,
                    oidc_locale=guessed_locale,
                    oidc_zoneinfo=guessed_zoneinfo,
                    override_if_empty_only=True,
                )
            except Exception as e:
                try:
                    print(f"[settings-seed] skip ({e})", flush=True)
                except Exception:
                    pass

        # Liaison OIDC (inchangé)
        u_db.oidc_provider = issuer
        u_db.oidc_sub = sub
        await session.commit()

        # Création unique de la clé "browser" à l'inscription
        _, browser_full_key = await create_browser_api_key(session, tenant_id=u_db.tenant_id, user_id=u_db.id)
        await session.commit()
    else:
        browser_full_key = None
        existing = await get_active_browser_key(session, user_id=u_db.id)
        if not existing:
            _, browser_full_key = await create_browser_api_key(session, tenant_id=u_db.tenant_id, user_id=u_db.id)
        # Si l'utilisateur existait mais n'a aucun réglage, tente un seed "soft"
        try:
            from sqlalchemy import select as _select
            prof = await session.get(UserProfile, u_db.id)
            has_settings = bool((prof and (prof.prefs_json or {}).get("settings")))
            if not has_settings:
                guessed_locale = (
                    (claims or {}).get("locale")
                    or (info or {}).get("locale")
                    or (at_claims or {}).get("locale")
                )
                guessed_zoneinfo = (
                    (claims or {}).get("zoneinfo")
                    or (info or {}).get("zoneinfo")
                    or (at_claims or {}).get("zoneinfo")
                )
                await seed_initial_settings(
                    session, u_db,
                    request=request,
                    oidc_locale=guessed_locale,
                    oidc_zoneinfo=guessed_zoneinfo,
                    override_if_empty_only=True,
                )
        except Exception as e:
            try:
                print(f"[settings-seed-existing] skip ({e})", flush=True)
            except Exception:
                pass
        await session.commit()

    # ---- 6) JWT applicatif + cookies + redirect -----------------------------
    token = jwt_create(u_db.id, u_db.tenant_id, bool(u_db.is_admin))

    # Cookie logout hint: secure seulement si HTTPS (dev localhost => False)
    secure_cookie = bool(request and request.url.scheme == "https")

    if id_token and response is not None:
        response.set_cookie(
            "oidc_id_token_hint", id_token,
            max_age=3600, httponly=True, secure=secure_cookie, samesite="lax"
        )

    if final_redirect:
        frag = f"token={quote_plus(token)}"
        if browser_full_key:
            frag += f"&apiKey={quote_plus(browser_full_key)}"
        url = f"{final_redirect}#{frag}"
        resp = RedirectResponse(url)
        if id_token:
            resp.set_cookie(
                "oidc_id_token_hint", id_token,
                max_age=3600, httponly=True, secure=secure_cookie, samesite="lax"
            )
        return resp

    body = f"<pre>token={token}</pre>"
    if browser_full_key:
        body += f"\n<pre>apiKey={browser_full_key}</pre>"
    html = HTMLResponse(f"<html><body>{body}</body></html>")
    if id_token:
        html.set_cookie(
            "oidc_id_token_hint", id_token,
            max_age=3600, httponly=True, secure=secure_cookie, samesite="lax"
        )
    return html

# ============================= PROVISIONING / KEYS ============================

class WebhookPaymentIn(ApiKeyCreateIn):
    provider: str = "stripe"
    event: str = "checkout.completed"
    customer_email: str
    tenant_name: Optional[str] = None
    tokens_credit: Optional[int] = None  # <-- créditer des tokens via webhook

@app.post("/webhooks/payment", response_model=ApiKeyOut)
async def payment_webhook(payload: WebhookPaymentIn, session: SessionLocal = Depends(get_session)):
    email = payload.customer_email.lower()
    t = (await session.execute(select(Tenant).where(Tenant.name == (payload.tenant_name or email)))).scalars().first()
    if not t:
        t = Tenant(name=payload.tenant_name or email)
        session.add(t)
        await session.flush()
    u = (await session.execute(select(User).where(User.email == email))).scalars().first()
    if not u:
        u = User(tenant_id=t.id, email=email, password_hash=hash_password(jwt.encode({"rnd": "x"}, "x", algorithm="HS256")), is_admin=False)
        session.add(u)
        await session.flush()

    # Génération de clé
    from core import generate_api_key  # import local pour éviter pollution namespace
    full, prefix, last4, h = generate_api_key()
    key = ApiKey(
        tenant_id=t.id,
        user_id=u.id,
        name=f"{payload.provider}:{payload.event}",
        prefix=prefix,
        last4=last4,
        hash=h,
        monthly_seconds=int(payload.monthly_seconds or SETTINGS.default_monthly_seconds),
        active=True,
        enc_value=encrypt_full_api_key(full),
    )
    session.add(key)

    # Crédit de tokens optionnel
    if payload.tokens_credit and int(payload.tokens_credit) > 0:
        txn = TokenTransaction(
            tenant_id=t.id, user_id=u.id, api_key_id=None, run_id=None, kind="credit",
            amount=int(payload.tokens_credit), note=f"{payload.provider}:{payload.event}"
        )
        session.add(txn)

    await session.commit()
    return ApiKeyOut(
        id=key.id, name=key.name, prefix=key.prefix, last4=key.last4,
        monthly_seconds=key.monthly_seconds, active=key.active, full_key=full, user_id=u.id
    )

class IssueKeyIn(ApiKeyCreateIn):
    tenant_id: str
    user_id: str
    name: str = "issued"

@app.post("/admin/issue-key", response_model=ApiKeyOut)
async def admin_issue_key(payload: IssueKeyIn, admin: User = Depends(dep_admin), session: SessionLocal = Depends(get_session)):
    if payload.tenant_id != admin.tenant_id:
        raise HTTPException(403, "Admin limité à son tenant")
    from core import generate_api_key
    full, prefix, last4, h = generate_api_key()
    expires_at = datetime.fromisoformat(payload.expires_at) if payload.expires_at else None
    key = ApiKey(
        tenant_id=payload.tenant_id, user_id=payload.user_id, name=payload.name,
        prefix=prefix, last4=last4, hash=h, active=True,
        monthly_seconds=int(payload.monthly_seconds or SETTINGS.default_monthly_seconds),
        expires_at=expires_at,
        enc_value=encrypt_full_api_key(full),
    )
    session.add(key)
    await session.commit()
    return ApiKeyOut(
        id=key.id, name=key.name, prefix=key.prefix, last4=key.last4,
        monthly_seconds=key.monthly_seconds, active=key.active, full_key=full, user_id=payload.user_id
    )

@app.post("/me/api-keys", response_model=ApiKeyOut)
async def create_my_api_key(payload: ApiKeyCreateIn, current: User = Depends(dep_jwt_user), session: SessionLocal = Depends(get_session)):
    from core import generate_api_key
    full, prefix, last4, h = generate_api_key()
    expires_at = datetime.fromisoformat(payload.expires_at) if payload.expires_at else None
    key = ApiKey(
        tenant_id=current.tenant_id, user_id=current.id, name=payload.name,
        prefix=prefix, last4=last4, hash=h, active=True,
        monthly_seconds=int(payload.monthly_seconds or SETTINGS.default_monthly_seconds),
        expires_at=expires_at,
        enc_value=encrypt_full_api_key(full),
    )
    session.add(key)
    await session.commit()
    return ApiKeyOut(
        id=key.id, name=key.name, prefix=key.prefix, last4=key.last4,
        monthly_seconds=key.monthly_seconds, active=key.active, full_key=full, user_id=current.id
    )

@app.get("/me/api-keys", response_model=List[ApiKeyOut])
async def list_my_api_keys(
    include_full: bool = False,
    current: User = Depends(dep_jwt_user),
    session: SessionLocal = Depends(get_session),
):
    rows = (await session.execute(
        select(ApiKey).where(ApiKey.user_id == current.id).order_by(ApiKey.created_at.desc())
    )).scalars().all()
    out = []
    for r in rows:
        full = None
        if include_full and r.user_id == current.id:
            # Par prudence, on ne renvoie en clair QUE la clé 'browser'
            if r.name == "browser":
                try:
                    full = decrypt_full_api_key(r.enc_value)
                except Exception:
                    full = None
        out.append(
            ApiKeyOut(
                id=r.id, name=r.name, prefix=r.prefix, last4=r.last4,
                monthly_seconds=r.monthly_seconds, active=r.active, user_id=r.user_id,
                full_key=full,
            )
        )
    return out

@app.post("/me/api-keys/{api_key_id}/revoke", response_model=ApiKeyOut)
async def revoke_my_api_key(api_key_id: str, current: User = Depends(dep_jwt_user), session: SessionLocal = Depends(get_session)):
    r = await session.get(ApiKey, api_key_id)
    if not r or r.user_id != current.id:
        raise HTTPException(404, "Clé introuvable")
    r.active = False
    await session.commit()
    return ApiKeyOut(
        id=r.id, name=r.name, prefix=r.prefix, last4=r.last4,
        monthly_seconds=r.monthly_seconds, active=r.active, user_id=r.user_id
    )

# ============================= RUNS (simulateur générique) ====================

@app.post("/run", response_model=RunOut)
async def run_flow(req: RunRequest, bg: BackgroundTasks, key: ApiKey = Depends(dep_api_key), session: SessionLocal = Depends(get_session)):
    # Idempotency
    if req.idempotency_key:
        existing = (await session.execute(
            select(Run).where(Run.api_key_id == key.id, Run.idempotency_key == req.idempotency_key).order_by(Run.submitted_at.desc())
        )).scalars().first()
        if existing:
            return RunOut(run_id=existing.id, status=existing.status, prefect_flow_run_id=existing.prefect_flow_run_id)

    expected = int(req.expected_seconds_hint or 5)
    ok, used, allowed = await check_quota(session, key, expected)
    if not ok:
        raise HTTPException(402, f"Quota seconds dépassé: {used}/{allowed} utilisés ce mois")

    # Vérif tokens anticipée
    await ensure_expected_tokens(session, key, expected)

    run = Run(
        tenant_id=key.tenant_id, api_key_id=key.id, user_id=key.user_id,
        deployment_name=req.deployment_name, parameters=req.parameters,
        idempotency_key=req.idempotency_key, status="submitted",
        parent_run_id=req.parent_run_id
    )
    session.add(run)
    await session.flush()
    run.prefect_flow_run_id = f"sim-{run.id[:8]}"
    run.status = "scheduled"
    await session.commit()
    bg.add_task(_simulate_job, run.id, expected)
    return RunOut(run_id=run.id, status=run.status, prefect_flow_run_id=run.prefect_flow_run_id)

@app.get("/runs/{run_id}", response_model=RunStatusOut)
async def run_status(run_id: str, session: SessionLocal = Depends(get_session)):
    r = await session.get(Run, run_id)
    if not r:
        raise HTTPException(404, "Run not found")

    # Sync depuis Windmill si applicable
    if r.prefect_flow_run_id and r.status not in ("completed", "failed", "cancelled", "crashed"):
        try:
            wm = await wm_get_job(r.prefect_flow_run_id)
            from windmill_client import _map_wm_status  # type: ignore
            mapped = _map_wm_status(wm)
            if mapped != r.status:
                r.status = mapped
                if mapped == "running" and not r.started_at:
                    r.started_at = utcnow()
                if mapped in ("completed", "failed", "cancelled", "crashed"):
                    if not r.finished_at:
                        r.finished_at = utcnow()
                    secs = seconds_between(r.started_at, r.finished_at)
                    r.billed_seconds = max(0, secs)
                    if secs > 0:
                        entry = UsageLedger(
                            tenant_id=r.tenant_id, api_key_id=r.api_key_id, run_id=r.id,
                            seconds=secs, kind="run", note=mapped
                        )
                        session.add(entry)
                await session.commit()
        except HTTPException:
            pass

    # Débit tokens si terminé
    await charge_run_tokens_if_needed(session, r)

    used: Optional[int] = None
    allowed: Optional[int] = None
    token_bal_after: Optional[int] = None
    if r.api_key_id:
        used = await used_seconds_this_month(session, r.api_key_id)
        ak = await session.get(ApiKey, r.api_key_id)
        allowed = ak.monthly_seconds if ak else None
        if ak and ak.user_id:
            token_bal_after = await tokens_balance(session, ak.user_id)

    # --- NEW: facturation nette des enfants (récursif)
    async def _real_billed_seconds(sess, rid: str) -> int:
        from sqlalchemy import select
        cur = await sess.get(Run, rid)
        if not cur:
            return 0
        own = int(cur.billed_seconds or 0)
        children = (await sess.execute(
            select(Run.id).where(Run.parent_run_id == rid)
        )).scalars().all()
        if not children:
            return own
        subtotal_child = 0
        for cid in children:
            subtotal_child += await _real_billed_seconds(sess, cid)
        return max(0, own - subtotal_child)

    real_net = await _real_billed_seconds(session, r.id)

    return RunStatusOut(
        run_id=r.id, status=r.status,
        started_at=r.started_at.isoformat() if r.started_at else None,
        finished_at=r.finished_at.isoformat() if r.finished_at else None,
        billed_seconds=r.billed_seconds, billed_tokens=r.billed_tokens, error=r.error,
        quota_used=used, quota_allowed=allowed, token_balance_after=token_bal_after,
        real_billed_seconds=real_net
    )





# ============================= MARKETPLACE CRÉATEURS ==========================

def _visible_to_user(fn: Function, caller: Optional[User]) -> bool:
    if _is_public(fn):
        return True
    if caller and caller.tenant_id == fn.tenant_id:
        return True
    return False




# ============================= TOKENS: endpoints ==============================

@app.get("/me/tokens/balance", response_model=TokenBalanceOut)
async def get_my_balance(current: User = Depends(dep_jwt_user), session: SessionLocal = Depends(get_session)):
    bal = await tokens_balance(session, current.id)
    return TokenBalanceOut(user_id=current.id, balance=bal)

@app.get("/me/tokens/transactions", response_model=dict)
async def get_my_transactions(
    limit: int = Query(50, ge=1, le=200, description="Max transactions per page"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Paginated list of user's token transactions.
    Returns a small page (limit/offset style) to avoid loading everything at once.
    Ordered newest first.
    """
    # Count total (for has_more)
    total_q = select(func.count()).select_from(TokenTransaction).where(TokenTransaction.user_id == current.id)
    total = (await session.scalar(total_q)) or 0

    # Fetch page
    q = (
        select(TokenTransaction)
        .where(TokenTransaction.user_id == current.id)
        .order_by(TokenTransaction.at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = (await session.scalars(q)).all()

    items = [
        TokenTxnOut(
            id=r.id,
            at=r.at.isoformat(),
            kind=r.kind,
            amount=r.amount,
            note=r.note,
            api_key_id=r.api_key_id,
            run_id=r.run_id,
        )
        for r in rows
    ]

    has_more = offset + limit < total

    return {
        "items": items,
        "offset": offset,
        "limit": limit,
        "total": total,
        "has_more": has_more,
        "next_offset": offset + limit if has_more else None,
    }

@app.post("/admin/tokens/grant", response_model=TokenTxnOut)
async def admin_grant_tokens(payload: AdminGrantTokensIn, admin: User = Depends(dep_admin), session: SessionLocal = Depends(get_session)):
    target = await session.get(User, payload.user_id)
    if not target:
        raise HTTPException(404, "Utilisateur introuvable")
    if target.tenant_id != admin.tenant_id:
        raise HTTPException(403, "Admin limité à son tenant")
    if payload.amount == 0:
        raise HTTPException(400, "Montant nul")
    kind = "credit" if payload.amount > 0 else "adjustment"
    txn = TokenTransaction(
        tenant_id=target.tenant_id, user_id=target.id, api_key_id=None, run_id=None,
        kind=kind, amount=int(payload.amount), note=payload.note or "admin grant"
    )
    session.add(txn)
    await session.commit()
    return TokenTxnOut(id=txn.id, at=txn.at.isoformat(), kind=txn.kind, amount=txn.amount, note=txn.note, api_key_id=None, run_id=None)

# ============================= HEALTH & ROOT ==================================

@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok", "time": utcnow().isoformat(), "service": SETTINGS.service_name, "is_backend": True}


@app.options("/health", include_in_schema=False)
async def health_preflight():
    # Répond OK aux preflights CORS (évite "OPTIONS /health 400")
    return Response(status_code=204)


@app.get("/welcome", include_in_schema=False)
async def welcome():
    return HTMLResponse(f"""
    <html><body>
      <h1>{SETTINGS.service_name}</h1>
      <p>API en ligne — voir <a href="/api-docs">/api-docs</a> ou <a href="/health">/health</a>.</p>
    </body></html>""")

@app.get("/auth/callback", include_in_schema=False)
async def auth_callback_spa():
    """
    Sert l'app SPA sur /auth/callback pour que le front lise le hash (#token=...&apiKey=...).
    """
    index_path = dist_dir / "index.html"
    if index_path.exists():
        return HTMLResponse(index_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Build not found</h1>", status_code=404)

# ---------------------------------------------------------------------------
# OpenAPI: n’exposer QUE la spec des endpoints /v0 (une seule spec pour l’app)
# ---------------------------------------------------------------------------
def _only_v0_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    # Autoriser uniquement les fonctions d'endpoint venant de services.v0.*
    ALLOWED_MODULE_PREFIXES = ("services.v0",)

    v0_routes = []
    for r in app.routes:
        path = getattr(r, "path", "")
        show = getattr(r, "include_in_schema", True)
        if not (show and (path == "/v0" or path.startswith("/v0/"))):
            continue

        # Vérifie le module de la fonction handler
        endpoint = getattr(r, "endpoint", None)
        mod = getattr(endpoint, "__module__", "") if endpoint else ""
        allow = any(
            mod == p or mod.startswith(p + ".")
            for p in ALLOWED_MODULE_PREFIXES
        )
        if allow:
            v0_routes.append(r)

    schema = get_openapi(
        title=f"{SETTINGS.service_name} — API v0",
        version="0",
        description="Public API v0 only.",
        routes=v0_routes,
    )

    # Préfix visuel des paths avec API_PREFIX (sans section 'servers')
    if API_PREFIX:
        new_paths = {}
        for p, val in (schema.get("paths") or {}).items():
            new_paths[f"{API_PREFIX}{p}"] = val
        schema["paths"] = new_paths

    schema.pop("servers", None)
    app.openapi_schema = schema
    return app.openapi_schema

# S’assurer que l’override est actif
app.openapi = _only_v0_openapi  # type: ignore

# Alias pratiques (même spec, pas de doublons) :
@app.get("/v0/openapi.json", include_in_schema=False)
def _v0_openapi_proxy():
    # Utilise la même spec que /openapi.json pour éviter les divergences
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/openapi.json")

@app.get("/v0/openapi.yaml", include_in_schema=False)
def _v0_openapi_yaml():
    import yaml
    from fastapi.responses import PlainTextResponse
    schema = app.openapi()  # récupère la spec JSON déjà générée
    text = yaml.safe_dump(schema, sort_keys=False, allow_unicode=True)
    return PlainTextResponse(text, media_type="application/yaml")

@app.get("/v0/docs", include_in_schema=False)
def _v0_docs_proxy():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/api-docs")

from waitlist import router as waitlist_router
app.include_router(waitlist_router)

# Routes additionnelles (Windmill bridge)
app.include_router(editor_router)
app.include_router(s3_router)
app.include_router(gateway_router)  # AVANT s3_public_router pour que /dl/{token}/content soit matché avant /dl/{token}
app.include_router(s3_public_router)
app.include_router(publish_router)
app.include_router(router_public)
app.include_router(router_private)
app.include_router(functions_router)
app.include_router(my_functions_router)
app.include_router(catalog_router)
app.include_router(user_profiles_router)
app.include_router(favorites_router)
app.include_router(runs_router)
app.include_router(files_router)
app.include_router(model_caching_router)
app.include_router(admin_router)
app.include_router(admin_waitlist_router)
app.include_router(feedback_router)
app.include_router(v0_router)
app.include_router(settings_router)
app.include_router(my_ai_usage_router)
app.include_router(ideas_router)
app.include_router(compute_tiers_router)
app.include_router(articles_router)
app.include_router(stripe_router)
app.include_router(stripe_webhook_router)

# SaaS routers
app.include_router(saas_api_router)
app.include_router(saas_stripe_router)
app.include_router(saas_webhook_router)
app.include_router(saas_runtime_router)

# MCP routers (Model Context Protocol)
app.include_router(mcp_router)
app.include_router(mcp_ws_router)
app.include_router(mcp_oauth_router)  # OAuth endpoints at root: /authorize, /token, /register

# GitHub Import (Claude CLI)
app.include_router(github_import_router)

# Claude Assist (Admin AI assistant for editor)
app.include_router(claude_assist_router)

# Deploy API (CLI/SDK deploy endpoint)
app.include_router(deploy_api_router)





# Santé simple
@app.get("/healthz")
def healthz():
    return {"ok": True}



from fastapi.responses import HTMLResponse
import pathlib
from fastapi.staticfiles import StaticFiles

# 1) Dossier du build Vite (créé par `npm run build`)
dist_dir = pathlib.Path("/app/frontend/dist")
if not dist_dir.exists():
    # fallback dev: permet de survivre sans build (ne sert que des assets bruts)
    dist_dir = pathlib.Path(__file__).parent / "frontend" / "src" / "static"

# 2) Static « legacy » (si tu as encore des fichiers dans src/static)
static_dir = pathlib.Path(__file__).parent / "frontend" / "src" / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir), html=True), name="static")

# 3) api-doc (inchangé)
@app.get("/api-doc", include_in_schema=False)
async def api_doc():
    path = pathlib.Path("frontend/src/api-dynamic-doc.html")
    if not path.exists():
        return HTMLResponse("<h1>api-docs.html not found</h1>", status_code=404)
    return HTMLResponse(path.read_text(encoding="utf-8"))

# Redirection /redoc → /api-doc
@app.get("/redoc", include_in_schema=False)
async def redoc_redirect():
    return RedirectResponse(url="/api-doc", status_code=301)

# 4) SPA: servir le build Vite sur /
#    (les routes API sont déjà enregistrées plus haut et seront matchées avant)

from fastapi.responses import FileResponse, Response, PlainTextResponse

@app.get("/favicon.ico", include_in_schema=False)
@app.head("/favicon.ico", include_in_schema=False)
@app.get("/favicon.svg", include_in_schema=False)
@app.head("/favicon.svg", include_in_schema=False)
async def serve_favicon():
    """Serve favicon with safe fallback if missing."""
    try:
        # 1) chemin principal (dans le build Vite)
        svg_path = dist_dir / "favicon.svg"
        ico_path = dist_dir / "favicon.ico"

        if svg_path.exists():
            return FileResponse(svg_path, media_type="image/svg+xml")
        elif ico_path.exists():
            return FileResponse(ico_path, media_type="image/x-icon")

        # 2) fallback legacy static/
        static_svg = static_dir / "favicon.svg"
        static_ico = static_dir / "favicon.ico"
        if static_svg.exists():
            return FileResponse(static_svg, media_type="image/svg+xml")
        elif static_ico.exists():
            return FileResponse(static_ico, media_type="image/x-icon")

        # 3) dernier recours : petit SVG inline noir par défaut
        default_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">
          <circle cx="10" cy="10" r="8" fill="black"/>
          <path d="M8 10.5l2 2 4-4" stroke="white" stroke-width="2" fill="none" stroke-linecap="round"/>
        </svg>"""
        return Response(default_svg, media_type="image/svg+xml")
    except Exception as e:
        print(f"[favicon] fallback triggered: {e}", flush=True)
        # même fallback minimaliste
        return Response(
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'><circle cx='10' cy='10' r='8' fill='black'/></svg>",
            media_type="image/svg+xml",
        )

assets_dir = dist_dir / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir), html=False), name="assets")

# Sitemaps statiques (/sitemaps/*.xml, *.xml.gz)
sitemaps_dir = dist_dir / "sitemaps"
if sitemaps_dir.exists():
    app.mount(
        "/sitemaps",
        StaticFiles(directory=str(sitemaps_dir), html=False),
        name="sitemaps",
    )

# ⚠️ IMPORTANT :
# Les vraies routes publiques /sitemap.xml et /robots.txt sont définies plus bas
# avec la nouvelle logique (index dynamique qui pointe vers /sitemaps/* générés
# par ton script Python).
# Si on garde ces anciennes routes sur le même chemin, FastAPI les matche en
# premier → tu vois encore le vieux sitemap Vite.
#
# On les garde uniquement pour debug sous des URLs cachées.
@app.get("/__legacy_sitemap.xml", include_in_schema=False)
async def serve_legacy_sitemap():
    p = dist_dir / "sitemap.xml"
    if p.exists():
        return FileResponse(p, media_type="application/xml")
    return Response(
        "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'></urlset>",
        media_type="application/xml",
    )

@app.get("/__legacy_robots.txt", include_in_schema=False)
async def serve_legacy_robots():
    p = dist_dir / "robots.txt"
    if p.exists():
        return FileResponse(p, media_type="text/plain")
    base = "https://functory.dev"  # ou utilise _public_base_url(request) si tu veux
    return PlainTextResponse(
        f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n"
    )

@app.get("/", include_in_schema=False)
async def spa_index():
    index_path = dist_dir / "index.html"
    if index_path.exists():
        return HTMLResponse(index_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Build not found</h1>", status_code=404)



from fastapi.responses import FileResponse

@app.get("/sitemap.xml", include_in_schema=False)
async def serve_sitemap(request: Request):
    """
    Sitemap 'index' dynamique :
    - Si dist/sitemaps contient des fichiers *.xml / *.xml.gz,
      on renvoie un <sitemapindex> qui les référence tous.
    - Sinon, fallback sur dist/sitemap.xml (ancien sitemap Vite) si présent.
    """
    _sitemaps_dir = sitemaps_dir  # utilise le dossier déjà défini plus haut
    entries: list[str] = []

    if _sitemaps_dir.exists() and _sitemaps_dir.is_dir():
        for name in sorted(os.listdir(_sitemaps_dir)):
            if not (name.endswith(".xml") or name.endswith(".xml.gz")):
                continue
            loc = f"{_public_base_url(request)}/sitemaps/{name}"
            entries.append(f"  <sitemap><loc>{loc}</loc></sitemap>")

        if entries:
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(entries)
                + "\n</sitemapindex>\n"
            )
            return Response(xml, media_type="application/xml")

    # Fallback : ancien sitemap dist/sitemap.xml si jamais aucune entrée dynamique
    p = dist_dir / "sitemap.xml"
    if p.exists():
        return FileResponse(p, media_type="application/xml")

    # Fallback ultime : urlset vide
    return Response(
        "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'></urlset>",
        media_type="application/xml",
    )

@app.get("/robots.txt", include_in_schema=False)
async def serve_robots():
    p = dist_dir / "robots.txt"
    if p.exists():
        return FileResponse(p, media_type="text/plain")
    base = "https://functory.dev"  # ou calcule via _public_base_url(request)
    return PlainTextResponse(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")


# Fallback SPA: toute route non-API/non-docs renvoie index.html
@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str):
    reserved_prefixes = (
        "api/", "v0/", "v1/", "docs", "redoc", "openapi.json", "health", "static/", "api-doc", "sitemaps/",
        # OAuth MCP routes (must NOT be captured by SPA fallback)
        # NOTE: "mcp/auth" is a FRONTEND route (React SPA), NOT backend - don't include "mcp/" here
        ".well-known/", "authorize", "token", "revoke", "register", "mcp/oauth/",
    )
    if full_path.startswith(reserved_prefixes):
        return HTMLResponse("<h1>Not Found</h1>", status_code=404)
    index_path = dist_dir / "index.html"
    if index_path.exists():
        return HTMLResponse(index_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Build not found</h1>", status_code=404)