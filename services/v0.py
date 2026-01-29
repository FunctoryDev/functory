# services/v0.py
from __future__ import annotations

from typing import Optional, List, Dict, Any, Tuple
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Body, Request, UploadFile, File, Form
from starlette.responses import StreamingResponse, Response, RedirectResponse
import json
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from fastapi import Header

# ==== Core deps / models ====
from core import (
    get_session, utcnow,
    User, ApiKey, Function, FunctionVersion, Run,
    tokens_balance,            # official async util
    hash_api_key,              # full key verification
)

# -------- Optional (guard all imports/fields) --------
try:
    from core import FunctionRating  # reviews table
except Exception:
    FunctionRating = None  # type: ignore

try:
    from core import TokenTransaction  # alternate ledger
except Exception:
    TokenTransaction = None  # type: ignore


def D(x):  # small decimal helper
    try:
        return float(Decimal(str(x)))
    except Exception:
        return float(x)


router = APIRouter(prefix="/v0", tags=["api-v0"])

# ---------------------------------------------------------------------------
# Log filtering parity (frontend ⇄ backend) — unifié avec fallbacks
# ---------------------------------------------------------------------------
try:
    from services.log_filter import (
        normalize_logs_for_display,
        extract_function_return,
        is_likely_sse_dump,
        sse_to_user_log,
        parse_sse_dump,
    )
except Exception:
    def normalize_logs_for_display(text: str = "", strategy: str = "smart") -> str:
        return str(text or "")
    def extract_function_return(val):
        return None
    def is_likely_sse_dump(t: str = "") -> bool:
        return False
    def sse_to_user_log(s: str = "") -> str:
        return ""
    def parse_sse_dump(s: str = "") -> Dict[str, Any]:
        return {"events": [], "finals": []}

# ---------------------------------------------------------------------------
# Pydantic models (for a clean, intuitive OpenAPI)
# ---------------------------------------------------------------------------

class TokensResponse(BaseModel):
    user_id: str | int
    tokens: int
    estimated_usd: float
    as_of: str

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "user_id": "usr_123",
                    "tokens": 125000,
                    "estimated_usd": 125.0,
                    "as_of": "2025-10-19T17:22:33.456Z"
                },
                {
                    "user_id": "usr_demo",
                    "tokens": 0,
                    "estimated_usd": 0.0,
                    "as_of": "2025-10-19T17:22:33.456Z"
                }
            ]
        }


class FunctionLite(BaseModel):
    id: Optional[str] = None
    function_id: Optional[str] = None
    slug: Optional[str] = None
    public_slug: Optional[str] = None
    path: Optional[str] = None
    name: Optional[str] = None
    title: Optional[str] = None
    display_name: Optional[str] = None
    visibility: Optional[str] = None
    created_by: Optional[str] = None
    created_at: Optional[str] = None

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "id": "f_abc123",
                    "slug": "image-enhancer",
                    "title": "Image Enhancer",
                    "visibility": "public",
                    "created_by": "usr_123",
                    "created_at": "2025-10-17T12:00:00Z"
                },
                {
                    "id": "f_def456",
                    "slug": "background-remover",
                    "title": "Background Remover",
                    "visibility": "public",
                    "created_by": "usr_456",
                    "created_at": "2025-10-16T09:30:00Z"
                }
            ]
        }


class SearchResponse(BaseModel):
    # More explicit names for the docs
    query: str
    total: int
    items: List[FunctionLite]

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "query": "image",
                    "total": 2,
                    "items": [
                        {
                            "id": "f_abc123",
                            "slug": "image-enhancer",
                            "title": "Image Enhancer",
                            "visibility": "public",
                            "created_by": "usr_123",
                            "created_at": "2025-10-17T12:00:00Z"
                        },
                        {
                            "id": "f_def456",
                            "slug": "background-remover",
                            "title": "Background Remover",
                            "visibility": "public",
                            "created_by": "usr_456",
                            "created_at": "2025-10-16T09:30:00Z"
                        }
                    ]
                },
                {
                    "query": "qr",
                    "total": 1,
                    "items": [
                        {
                            "id": "f_qr001",
                            "slug": "qr-generator",
                            "title": "QR Code Generator",
                            "visibility": "public",
                            "created_by": "usr_qr",
                            "created_at": "2025-10-14T08:15:00Z"
                        }
                    ]
                }
            ]
        }


class VersionLite(BaseModel):
    id: Optional[str] = None
    created_at: Optional[str] = None


class ManifestResponse(BaseModel):
    function: FunctionLite
    version: VersionLite
    manifest: Optional[Dict[str, Any]] = None
    config: Optional[Dict[str, Any]] = None
    inputs_schema: Optional[Dict[str, Any]] = None

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "function": {
                        "id": "f_abc123",
                        "slug": "image-enhancer",
                        "title": "Image Enhancer",
                        "visibility": "public"
                    },
                    "version": {"id": "fv_001", "created_at": "2025-10-17T12:00:00Z"},
                    "manifest": {"entrypoint": "main:enhance", "runtime": "python3.11"},
                    "inputs_schema": {
                        "type": "object",
                        "properties": {
                            "image_url": {"type": "string", "format": "uri"},
                            "strength": {"type": "number", "minimum": 0, "maximum": 1}
                        },
                        "required": ["image_url"]
                    }
                },
                {
                    "function": {
                        "id": "f_def456",
                        "slug": "background-remover",
                        "title": "Background Remover",
                        "visibility": "public"
                    },
                    "version": {"id": "fv_007", "created_at": "2025-10-18T09:30:00Z"},
                    "manifest": {"entrypoint": "main:remove_bg", "runtime": "python3.10"},
                    "config": {"gpu": False}
                }
            ]
        }


class RunRequest(BaseModel):
    """
    Simple, intuitive input schema to execute a function.
    """
    inputs: Dict[str, Any] = Field(
        default_factory=dict,
        description="Key-value input arguments for the function."
    )
    max_tokens: Optional[int] = Field(
        default=None, ge=1,
        description="Maximum tokens allowed for this run (stop/error if exceeded)."
    )

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "inputs": {"text": "Hello Functory!", "repeat": 2},
                    "max_tokens": 1000
                },
                {
                    "inputs": {"image_url": "https://example.com/cat.jpg", "strength": 0.6},
                    "max_tokens": 2000
                }
            ]
        }


class RunStatus(BaseModel):
    # Flexible model to document a run's status (all keys optional)
    id: Optional[str] = None
    run_id: Optional[str] = None
    function_id: Optional[str] = None
    function_version_id: Optional[str] = None
    status: Optional[str] = None
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_seconds: Optional[float] = None
    cost_tokens: Optional[int] = None
    result: Optional[Any] = None
    error: Optional[Any] = None

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "run_id": "run_123",
                    "function_id": "f_abc123",
                    "function_version_id": "fv_001",
                    "status": "completed",
                    "created_at": "2025-10-19T17:20:00Z",
                    "started_at": "2025-10-19T17:20:01Z",
                    "finished_at": "2025-10-19T17:20:01.120Z",
                    "duration_seconds": 0.12,
                    "cost_tokens": 12,
                    "result": "Hello Functory! Hello Functory!"
                },
                {
                    "run_id": "run_err",
                    "function_id": "f_err",
                    "status": "error",
                    "created_at": "2025-10-19T17:20:00Z",
                    "error": {"type": "ValueError", "message": "Missing required input 'image_url'"}
                }
            ]
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _col(model, name: str):
    """Return the column attribute if it exists on the model, else None."""
    return getattr(model, name, None)


async def _resolve_function_by_slug_or_id(
    session: AsyncSession,
    slug_or_id: str
) -> Tuple[Function, Optional[FunctionVersion]]:
    """
    Resolve a function from a slug (or equivalent field) OR an id.
    Never reference a non-existent field: build dynamically.
    """
    # 1) Try by "slug" (all common aliases)
    slug_fields = [
        "slug", "public_slug", "path", "full_slug", "name", "title", "display_name",
    ]
    slug_conds = []
    for f in slug_fields:
        c = _col(Function, f)
        if c is not None:
            slug_conds.append(c == slug_or_id)

    res: Optional[Function] = None
    if slug_conds:
        stmt_slug = select(Function).where(or_(*slug_conds))
        res = (await session.execute(stmt_slug)).scalars().first()

    # 2) Try by id
    if not res:
        id_fields = ["id", "function_id"]
        id_conds = []
        for f in id_fields:
            c = _col(Function, f)
            if c is not None:
                id_conds.append(c == slug_or_id)
        if id_conds:
            stmt_id = select(Function).where(or_(*id_conds))
            res = (await session.execute(stmt_id)).scalars().first()

    if not res:
        raise HTTPException(status_code=404, detail="Function not found")

    # 3) Latest version (if model present)
    last_ver = None
    try:
        if FunctionVersion is not None:
            fk = "function_id" if hasattr(FunctionVersion, "function_id") else None
            if fk:
                stmt_ver = (
                    select(FunctionVersion)
                    .where(getattr(FunctionVersion, fk) == res.id)
                    .order_by(getattr(FunctionVersion, "created_at", func.now()).desc())
                    .limit(1)
                )
                last_ver = (await session.execute(stmt_ver)).scalars().first()
    except Exception:
        last_ver = None

    return res, last_ver


def _extract_full_api_key_from_request(request: Request) -> Optional[str]:
    """
    Retrieve the raw API key from headers.
    Accepts:
      - X-API-Key: <full_key>
      - Authorization: ApiKey|APIKey|Api-Key|Token <full_key>
    Explicitly refuses Bearer (JWT).
    """
    x_api_key = request.headers.get("x-api-key")
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()

    auth = request.headers.get("authorization") or ""
    parts = auth.split(" ", 1)
    if len(parts) == 2:
        scheme, value = parts[0].strip().lower(), parts[1].strip()
        if scheme == "bearer":
            return None  # do NOT accept JWT in v0
        if scheme in ("apikey", "api-key", "token"):
            return value or None
    return None


async def _require_api_key(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> ApiKey:
    """
    Strong dependency: require a valid API key.
    - Format: <prefix>.<secret>
    - Accepted headers: X-API-Key OR Authorization: ApiKey <key>
    """
    raw = _extract_full_api_key_from_request(request)
    if not raw:
        raise HTTPException(status_code=401, detail="Missing API key (use 'X-API-Key: <full_key>' or 'Authorization: ApiKey <full_key>')")

    if "." not in raw:
        raise HTTPException(status_code=401, detail="Invalid API key format (expected '<prefix>.<secret>')")

    prefix = raw.split(".", 1)[0]
    rec: Optional[ApiKey] = (
        (await session.execute(select(ApiKey).where(ApiKey.prefix == prefix))).scalars().first()
    )
    if not rec or not rec.active:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")
    if getattr(rec, "expires_at", None) and rec.expires_at <= utcnow():
        raise HTTPException(status_code=401, detail="Expired API key")
    if rec.hash != hash_api_key(raw):
        raise HTTPException(status_code=401, detail="Invalid API key")

    # Store raw key (useful for internal forwarding)
    try:
        setattr(rec, "raw", raw)
    except Exception:
        pass
    return rec


async def _optional_api_key(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Optional[ApiKey]:
    try:
        return await _require_api_key(request, session)  # reuse the same logic
    except HTTPException:
        return None


def _as_fn_dict(fn: Function) -> Dict[str, Any]:
    return {
        "id": getattr(fn, "id", None),
        "slug": getattr(fn, "public_slug", None) or getattr(fn, "slug", None),
        "title": getattr(fn, "title", None),
        "visibility": getattr(fn, "visibility", None),
        "created_by": getattr(fn, "created_by", None),
        "created_at": getattr(fn, "created_at", None).isoformat() if getattr(fn, "created_at", None) else None,
    }


def _as_run_dict(run: Run) -> Dict[str, Any]:
    """Safely serialize a Run without assuming columns."""
    out: Dict[str, Any] = {}
    for k in (
        "id", "run_id", "function_id", "function_version_id",
        "status", "user_id", "duration_seconds", "cost_tokens"
    ):
        if hasattr(run, k):
            out[k] = getattr(run, k)
    for ts in ("created_at", "started_at", "finished_at"):
        v = getattr(run, ts, None)
        if v is not None:
            try:
                out[ts] = v.isoformat()
            except Exception:
                pass
    # Some models store result/error
    for extra in ("result", "error"):
        if hasattr(run, extra):
            out[extra] = getattr(run, extra)
    return out


# ---------------------------------------------------------------------------
# 0) Internal bridge to gateway/submit (the only valid route to start a run)
# ---------------------------------------------------------------------------

_gateway_submit_handler = None
try:
    from apis.gateway_api import local_submit as _gateway_submit_handler  # type: ignore
except Exception:
    try:
        from services.gateway_api import local_submit as _gateway_submit_handler  # type: ignore
    except Exception:
        _gateway_submit_handler = None


# ---------------------------------------------------------------------------
# 1) Remaining token balance — AUTH = API KEY
# ---------------------------------------------------------------------------

@router.get(
    "/me/tokens",
    summary="Get remaining token balance (API key auth)",
    response_model=TokensResponse,
    responses={
        200: {
            "description": "Current remaining token balance.",
            "content": {
                "application/json": {
                    "examples": {
                        "smoke_balance_positive": {
                            "summary": "Positive balance",
                            "value": {
                                "user_id": "usr_123",
                                "tokens": 125000,
                                "estimated_usd": 125.0,
                                "as_of": "2025-10-19T17:22:33.456Z"
                            }
                        },
                        "smoke_zero_balance": {
                            "summary": "Zero balance",
                            "value": {
                                "user_id": "usr_demo",
                                "tokens": 0,
                                "estimated_usd": 0.0,
                                "as_of": "2025-10-19T17:22:33.456Z"
                            }
                        }
                    }
                }
            }
        },
        401: {"description": "Missing or invalid API key."}
    }
)
async def get_my_tokens_v0(
    key: ApiKey = Depends(_require_api_key),
    session: AsyncSession = Depends(get_session),
):
    user_id = key.user_id
    if not user_id:
        raise HTTPException(status_code=401, detail="API key not linked to a user")

    balance = await tokens_balance(session, user_id)
    est_usd = D(balance) / 1000.0  # same convention as initial v0

    return {
        "user_id": user_id,
        "tokens": int(balance or 0),
        "estimated_usd": float(round(est_usd, 6)),
        "as_of": utcnow().isoformat(),
    }


# ---------------------------------------------------------------------------
# 2) Search a function (public) — optional AUTH
# ---------------------------------------------------------------------------

@router.get(
    "/functions/search",
    summary="Search public functions",
    response_model=SearchResponse,
    responses={
        200: {
            "description": "Functions that match the query.",
            "content": {
                "application/json": {
                    "examples": {
                        "smoke_simple": {
                            "summary": "Search by keyword",
                            "value": {
                                "query": "image",
                                "total": 2,
                                "items": [
                                    {
                                        "id": "f_abc123",
                                        "slug": "image-enhancer",
                                        "title": "Image Enhancer",
                                        "visibility": "public",
                                        "created_by": "usr_123",
                                        "created_at": "2025-10-17T12:00:00Z"
                                    },
                                    {
                                        "id": "f_def456",
                                        "slug": "background-remover",
                                        "title": "Background Remover",
                                        "visibility": "public",
                                        "created_by": "usr_456",
                                        "created_at": "2025-10-16T09:30:00Z"
                                    }
                                ]
                            }
                        },
                        "smoke_slug_path": {
                            "summary": "Search using slug/path fragment",
                            "value": {
                                "query": "qr",
                                "total": 1,
                                "items": [
                                    {
                                        "id": "f_qr001",
                                        "slug": "qr-generator",
                                        "title": "QR Code Generator",
                                        "visibility": "public",
                                        "created_by": "usr_qr",
                                        "created_at": "2025-10-14T08:15:00Z"
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        }
    }
)
async def search_functions(
    q: str = Query(
        ...,
        min_length=1,
        description="Free-text query (name, title, path, description, ...)",
        # IMPORTANT: use `example` (single) to avoid generator errors on schema.examples
        example='image',
    ),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    key: Optional[ApiKey] = Depends(_optional_api_key),  # not required
):
    """
    Flexible search: only reference existing columns (name, title, path, description, ...).
    """
    ilike = f"%{q}%"
    searchable_fields = ["name", "title", "display_name", "slug", "public_slug", "path", "description"]
    conds = []
    for f in searchable_fields:
        c = _col(Function, f)
        if c is not None:
            try:
                conds.append(c.ilike(ilike))
            except Exception:
                pass

    if not conds:
        raise HTTPException(status_code=501, detail="No searchable text columns available on Function")

    stmt = select(Function).where(or_(*conds))

    # Sorting: popularity if available, else created_at if available
    order_cols = []
    pop = _col(Function, "popularity")
    if pop is not None:
        order_cols.append(func.coalesce(pop, 0).desc())
    created = _col(Function, "created_at")
    if created is not None:
        order_cols.append(created.desc())

    if order_cols:
        stmt = stmt.order_by(*order_cols)

    stmt = stmt.limit(limit)

    items = (await session.execute(stmt)).scalars().all()
    return {"query": q, "total": len(items), "items": [_as_fn_dict(f) for f in items]}


# ---------------------------------------------------------------------------
# 3) Get function manifest (latest published version) — optional AUTH
# ---------------------------------------------------------------------------

@router.get(
    "/functions/{slug_or_id}/manifest",
    summary="Get latest published manifest (exact same payload as public manifest)",
    response_model=Dict[str, Any],
    responses={
        200: {
            "description": "Latest public manifest for the function.",
            "content": {
                "application/json": {
                    "examples": {
                        "smoke_basic": {
                            "summary": "Basic manifest",
                            "value": {
                                "function": {
                                    "id": "f_abc123",
                                    "slug": "image-enhancer",
                                    "title": "Image Enhancer",
                                    "visibility": "public"
                                },
                                "version": {"id": "fv_001", "created_at": "2025-10-17T12:00:00Z"},
                                "manifest": {"entrypoint": "main:enhance", "runtime": "python3.11"},
                                "inputs_schema": {
                                    "type": "object",
                                    "properties": {
                                        "image_url": {"type": "string", "format": "uri"},
                                        "strength": {"type": "number", "minimum": 0, "maximum": 1}
                                    },
                                    "required": ["image_url"]
                                }
                            }
                        },
                        "smoke_with_config": {
                            "summary": "Manifest with config",
                            "value": {
                                "function": {
                                    "id": "f_def456",
                                    "slug": "background-remover",
                                    "title": "Background Remover",
                                    "visibility": "public"
                                },
                                "version": {"id": "fv_007", "created_at": "2025-10-18T09:30:00Z"},
                                "manifest": {"entrypoint": "main:remove_bg", "runtime": "python3.10"},
                                "config": {"gpu": False}
                            }
                        }
                    }
                }
            }
        },
        404: {"description": "Function or version not found."}
    }
)
async def get_function_manifest(
    slug_or_id: str,
    session: AsyncSession = Depends(get_session),
    key: Optional[ApiKey] = Depends(_optional_api_key),  # not required
):
    # On réutilise exactement la même construction que la route publique
    from services.public_functions_by_slug import _build_public_manifest  # type: ignore

    # Résolution fonction + dernière version
    fn, last_ver = await _resolve_function_by_slug_or_id(session, slug_or_id)
    if not last_ver:
        raise HTTPException(status_code=404, detail="No version found for this function")

    # Monetization (optionnelle)
    monet = None
    try:
        from core import FunctionMonetization  # type: ignore
        monet = (
            await session.execute(
                select(FunctionMonetization).where(FunctionMonetization.function_id == getattr(fn, "id", None))
            )
        ).scalars().first()
    except Exception:
        monet = None

    # ⬇️ Retourne STRICTEMENT le même dict que la fonction publique
    return _build_public_manifest(fn, latest=last_ver, monet=monet)


# ---------------------------------------------------------------------------
# 4) Run a function → direct proxy to gateway/submit — AUTH = API KEY
# ---------------------------------------------------------------------------

from core import FileAsset, UploadSession, SETTINGS   # ⬅️ nécessaires pour /files/upload
from apis.s3_api import _s3_client, _ensure_bucket, BUCKET_PUBLIC, BUCKET_PRIVATE, BUCKET_TMP

# ---------------------------------------------------------------------------
# S3FILE compaction helpers
# ---------------------------------------------------------------------------
async def _make_download_url_for_bucket_key(
    *,
    bucket: str,
    object_key: str,
    filename_hint: str | None,
    request: Request,
    session: AsyncSession,
    key: ApiKey,
) -> str | None:
    """
    Tente de retrouver le FileAsset correspondant (bucket + object_key) pour
    fabriquer une URL de download *privée* (protégée par la clé API).
    """
    fa = (await session.execute(
        select(FileAsset).where(
            getattr(FileAsset, "bucket") == bucket,
            getattr(FileAsset, "object_key") == object_key,
        )
    )).scalars().first()
    if not fa:
        return None
    # Sécurité locataire + état
    if getattr(fa, "tenant_id", None) != key.tenant_id:
        return None
    if getattr(fa, "status", None) != "completed":
        return None

    # Construit l'URL absolue vers le stream protégé
    url = request.url_for("stream_file_content", file_id=fa.id)
    # Nom de fichier (priorité: hint -> meta.filename -> basename)
    fn = (
        filename_hint
        or (getattr(fa, "metadata_json", None) or {}).get("filename")
        or (object_key.rsplit("/", 1)[-1] if object_key else "file.bin")
    )
    return str(url.include_query_params(disposition="attachment", filename=fn))


async def _compact_s3_in_obj(
    obj: Any,
    request: Request,
    session: AsyncSession,
    key: ApiKey,
) -> Any:
    """
    Parcours récursif : remplace tout dict {_type:'s3file', ...} par
    {_type, url (privée), size, sha256, name}.
    """
    if isinstance(obj, dict):
        if obj.get("_type") == "s3file":
            bucket = obj.get("bucket")
            object_key = obj.get("key")
            name = obj.get("name") or obj.get("filename")
            # 1) Essaye de générer une URL privée via FileAsset
            url = None
            if bucket and object_key:
                url = await _make_download_url_for_bucket_key(
                    bucket=bucket,
                    object_key=object_key,
                    filename_hint=name,
                    request=request,
                    session=session,
                    key=key,
                )
            # 2) Fallback: si l'objet transporte déjà un chemin (ex: "/s3/uuid/content")
            if not url:
                raw = obj.get("url")
                if isinstance(raw, str) and raw:
                    base = str(request.base_url).rstrip("/")
                    prefix = router.prefix.rstrip("/")
                    url = f"{base}{prefix}{raw}" if raw.startswith("/") else raw
            return {
                "_type": "s3file",
                "url": url,
                "size": obj.get("size") or obj.get("size_bytes"),
                "sha256": obj.get("sha256") or obj.get("etag"),
                "name": name,
            }
        # Récursivité sur les sous-objets
        return {k: await _compact_s3_in_obj(v, request, session, key) for k, v in obj.items()}
    if isinstance(obj, list):
        return [await _compact_s3_in_obj(x, request, session, key) for x in obj]
    return obj

async def _finalize_result_for_client(
    val: Any,
    request: Request,
    session: AsyncSession,
    key: ApiKey,
) -> Any:
    """Point d'entrée unique pour la post-transformation côté v0."""
    return await _compact_s3_in_obj(val, request, session, key)

def _extract_s3_desc(obj: Any) -> Optional[Dict[str, Any]]:
    """Si obj est un s3file, retourne un petit dict {bucket,key,name,size,sha256,url?} sinon None."""
    if not isinstance(obj, dict) or obj.get("_type") != "s3file":
        return None
    return {
        "bucket": obj.get("bucket"),
        "key": obj.get("key"),
        "name": obj.get("name") or obj.get("filename"),
        "size": obj.get("size") or obj.get("size_bytes"),
        "sha256": obj.get("sha256") or obj.get("etag"),
        "url": obj.get("url"),
    }

async def _stream_file_from_bucket_key(
    *,
    bucket: str,
    object_key: str,
    filename: Optional[str],
    disposition: str,  # "attachment" | "inline"
    session: AsyncSession,
    key: ApiKey,
) -> StreamingResponse:
    """
    Stream direct depuis S3/MinIO côté serveur (pas de redirection).
    """
    # (Optionnel) Vérifie qu’on possède bien l’asset dans ce tenant et qu’il est disponible
    fa = (await session.execute(
        select(FileAsset).where(
            getattr(FileAsset, "bucket") == bucket,
            getattr(FileAsset, "object_key") == object_key,
        )
    )).scalars().first()
    if not fa or getattr(fa, "tenant_id", None) != key.tenant_id or getattr(fa, "status", None) != "completed":
        # Si pas d’enregistrement, on tente quand même le stream S3 (cas avancé); mais on perdra le content_type “riche”.
        fa = None

    s3 = _s3_client("internal")
    # Pour connaître la taille/type si possible
    try:
        head = s3.head_object(Bucket=bucket, Key=object_key)
    except Exception:
        head = {}
    try:
        obj = s3.get_object(Bucket=bucket, Key=object_key)
    except Exception as e:
        raise HTTPException(502, f"S3 get_object error: {e}")

    body = obj["Body"]
    media_type = (getattr(fa, "content_type", None)
                  or head.get("ContentType")
                  or obj.get("ContentType")
                  or "application/octet-stream")
    _filename = (
        filename
        or (getattr(fa, "metadata_json", {}) or {}).get("filename")
        or (object_key.rsplit("/", 1)[-1] if object_key else "file.bin")
    )
    headers = {
        "Content-Disposition": f'{disposition}; filename="{_filename}"',
    }
    if head.get("ContentLength") is not None:
        headers["Content-Length"] = str(head["ContentLength"])
    etag = (head.get("ETag") or obj.get("ETag") or "").strip('"')
    if etag:
        headers["ETag"] = etag
    return StreamingResponse(body, media_type=media_type, headers=headers)

def _wants_binary_download(as_opt: Optional[str], accept: Optional[str]) -> Tuple[bool, str]:
    """
    Retourne (True/False, disposition) où disposition ∈ {"attachment","inline"} si binaire souhaité.
    Priorité au query param ?as=download|inline, sinon Accept: application/octet-stream.
    """
    if as_opt in {"download", "inline"}:
        return True, ("attachment" if as_opt == "download" else "inline")
    if accept and "application/octet-stream" in accept.lower():
        return True, "attachment"
    return False, "attachment"


# ---------------------------------------------------------------------------
# 5) Read run state (simple and convenient for SDKs) — AUTH = API KEY
# ---------------------------------------------------------------------------

@router.get(
    "/runs/{run_id}",
    summary="Get run status/result by run_id",
    response_model=RunStatus,
    responses={
        200: {
            "description": "Run status and (if completed) result.",
            "content": {
                "application/json": {
                    "examples": {
                        "smoke_completed": {
                            "summary": "Completed run",
                            "value": {
                                "run_id": "run_123",
                                "function_id": "f_abc123",
                                "function_version_id": "fv_001",
                                "status": "completed",
                                "created_at": "2025-10-19T17:20:00Z",
                                "started_at": "2025-10-19T17:20:01Z",
                                "finished_at": "2025-10-19T17:20:01.120Z",
                                "duration_seconds": 0.12,
                                "cost_tokens": 12,
                                "result": {"_type": "s3file", "bucket": "public", "key": "abc/def/file.bin", "name": "file.bin", "size": 1024}
                            }
                        },
                        "smoke_error": {
                            "summary": "Errored run",
                            "value": {
                                "run_id": "run_err",
                                "function_id": "f_err",
                                "status": "error",
                                "created_at": "2025-10-19T17:20:00Z",
                                "error": {"type": "ValueError", "message": "Missing required input 'image_url'"}
                            }
                        }
                    }
                }
            }
        },
        404: {"description": "Run not found."}
    }
)
async def get_run_status(
    run_id: str,
    filter_logs: bool = Query(False, description="If true, add 'logs_filtered' to the payload using frontend-identical rules."),
    include_function_return: bool = Query(False, description="If true, add 'function_return' extracted with frontend-identical logic."),
    key: ApiKey = Depends(_require_api_key),
    session: AsyncSession = Depends(get_session),
    
):
    """
    Return a readable run state. Returned keys depend on the Run model.
    """
    # Search by run_id (or id) depending on available columns
    run_rec = None
    # 1) exact run_id
    c_run_id = _col(Run, "run_id")
    if c_run_id is not None:
        run_rec = (await session.execute(select(Run).where(c_run_id == run_id))).scalars().first()

    # 2) fallback: id (if the caller sent the internal id)
    if run_rec is None:
        c_id = _col(Run, "id")
        if c_id is not None:
            run_rec = (await session.execute(select(Run).where(c_id == run_id))).scalars().first()

    if not run_rec:
        raise HTTPException(status_code=404, detail="Run not found")

    out = _as_run_dict(run_rec)

    # ----- Optionnel: appliquer le même filtrage que le front
    if filter_logs:
        # On cherche une source plausible de logs/texte (équivalente aux candidats front)
        text_candidates: List[str] = []
        # 1) champ 'logs' direct si présent
        if hasattr(run_rec, "logs"):
            v = getattr(run_rec, "logs")
            if isinstance(v, str) and v:
                text_candidates.append(v)
        # 2) 'result' (peut être str ou JSON sérialisé)
        if hasattr(run_rec, "result"):
            v = getattr(run_rec, "result")
            if isinstance(v, str) and v:
                text_candidates.append(v)
            else:
                # si c'est un dict/json stocké, on tente quelques chemins texte connus
                try:
                    if isinstance(v, dict):
                        if isinstance(v.get("logs"), str):
                            text_candidates.append(v["logs"])
                        raw = v.get("raw") if isinstance(v.get("raw"), dict) else {}
                        if isinstance(raw.get("stdout"), str):
                            text_candidates.append(raw["stdout"])
                        if isinstance(v.get("result_stdout"), str):
                            text_candidates.append(v["result_stdout"])
                except Exception:
                    pass
        # 3) 'error' éventuellement textuel
        if hasattr(run_rec, "error"):
            v = getattr(run_rec, "error")
            if isinstance(v, str) and v:
                text_candidates.append(v)

        # On normalise avec la même stratégie que le front
        merged = "\n".join([t for t in text_candidates if t])
        if merged:
            out["logs_filtered"] = normalize_logs_for_display(merged, strategy="smart")

    if include_function_return:
        # Extraction robuste identique au front
        fr = None
        # on tente d'abord 'result' s'il existe (obj/json/str)
        if hasattr(run_rec, "result"):
            fr = extract_function_return(getattr(run_rec, "result"))
        # sinon on tente les logs/erreurs concaténés
        if fr is None:
            txts: List[str] = []
            for attr in ("logs", "error"):
                if hasattr(run_rec, attr):
                    v = getattr(run_rec, attr)
                    if isinstance(v, str) and v:
                        txts.append(v)
            if txts:
                fr = extract_function_return("\n".join(txts))
        if fr is not None:
            out["function_return"] = fr

    return out



@router.post(
    "/files/upload",
    summary="Upload a file (multipart/form-data) to S3/MinIO and persist a FileAsset record",
    responses={
        200: {
            "description": "Upload completed, returning FileAsset metadata and a protected download URL.",
            "content": {
                "application/json": {
                    "examples": {
                        "smoke_basic": {
                            "summary": "Completed upload (no share link)",
                            "value": {
                                "file_id": "fa_123",
                                "bucket": "tmp",
                                "object_key": "tenant/user_upload/2025/10/usr_123/abcd/file.bin",
                                "visibility": "private",
                                "content_type": "application/octet-stream",
                                "filename": "file.bin",
                                "size_bytes": 1024,
                                "etag": "9f86d081884c7d659a2feaa0c55ad015",
                                "download_url": "/v0/s3/fa_123/content?disposition=attachment&filename=file.bin"
                            }
                        },
                        "smoke_share_link": {
                            "summary": "Completed upload with time-boxed share link",
                            "value": {
                                "file_id": "fa_456",
                                "bucket": "public",
                                "object_key": "tenant/function_image/2025/10/f_abc123/ef01/logo.png",
                                "visibility": "public",
                                "content_type": "image/png",
                                "filename": "logo.png",
                                "size_bytes": 20480,
                                "etag": "0cc175b9c0f1b6a831c399e269772661",
                                "download_url": "/v0/s3/fa_456/content?disposition=attachment&filename=logo.png",
                                "share_link": "/dl/eyJ0eXAiOiJkb3dubG9hZCIsImZpZCI6ImZhXzQ1NiJ9...",
                                "share_expires_minutes": 15
                            }
                        }
                    }
                }
            }
        },
        400: {"description": "Bad request (e.g., empty file)."},
        401: {"description": "Missing or invalid API key."},
        502: {"description": "S3 error while uploading parts."}
    }
)
async def upload_file_multipart_v0(
    request: Request,
    file: UploadFile = File(..., description="File to upload"),
    asset_kind: str = Form(
        "user_upload",
        description="Logical category: user_upload | job_input | job_output | doc | profile_image | function_image | social_media ...",
    ),
    target_bucket: str = Form(
        "tmp",
        description=f"Target bucket: '{BUCKET_PUBLIC}' | '{BUCKET_PRIVATE}' | '{BUCKET_TMP}' (default: '{BUCKET_TMP}')",
    ),
    owner_id: Optional[str] = Form(
        None,
        description="Logical parent ID (default: the API key's user_id). Example: function_id for a function image.",
    ),
    part_size_mb: int = Form(
        8,
        description="Multipart chunk size in MB (min 5, max 256). The last chunk may be < 5 MB.",
    ),
    make_share_link_minutes: Optional[int] = Form(
        None,
        description="If provided, also returns a /dl/{token} link valid for N minutes.",
    ),
    key: ApiKey = Depends(_require_api_key),
    session: AsyncSession = Depends(get_session),
):
    """
    Accepts a file via `multipart/form-data` and performs a multipart upload to S3/MinIO,
    creating consistent FileAsset and UploadSession records. Returns metadata
    (file_id, bucket, object_key, size, and optionally a time-boxed share link).
    """
    import os, uuid, datetime
    from jose import jwt

    # -------- Helpers (minimal inline copies to avoid importing private functions) ----------
    def _choose_bucket_and_visibility(_asset_kind: str, _target_bucket: Optional[str]) -> tuple[str, str]:
        if _target_bucket:
            if _target_bucket not in {BUCKET_PUBLIC, BUCKET_PRIVATE, BUCKET_TMP}:
                raise HTTPException(400, f"invalid target_bucket (expected: {BUCKET_PUBLIC}|{BUCKET_PRIVATE}|{BUCKET_TMP})")
            if _target_bucket == BUCKET_PUBLIC:
                return BUCKET_PUBLIC, "public"
            if _target_bucket == BUCKET_PRIVATE:
                # For some asset kinds, private means tenant-wide visibility.
                vis = "tenant" if _asset_kind in {"user_upload", "job_input", "job_output", "doc"} else "private"
                return BUCKET_PRIVATE, vis
            return BUCKET_TMP, "private"
        return BUCKET_TMP, "private"

    def _build_object_key(*, tenant_id: str, _owner_id: str, _asset_kind: str, filename: str) -> str:
        base = (os.path.basename(filename) or "file.bin")[:180]
        now = datetime.datetime.now(tz=datetime.timezone.utc)
        return f"{tenant_id}/{_asset_kind}/{now:%Y}/{now:%m}/{_owner_id}/{uuid.uuid4().hex}/{base}"

    def _mint_download_token(*, file_id: str, user_id: str, minutes: int) -> str:
        now = utcnow()
        claims = {
            "typ": "download",
            "fid": file_id,
            "sub": user_id,
            "iat": int(now.timestamp()),
            "exp": int((now + datetime.timedelta(minutes=minutes)).timestamp()),
            "iss": SETTINGS.service_name,
            "aud": f"{SETTINGS.service_name}:download",
        }
        return jwt.encode(claims, SETTINGS.jwt_secret, algorithm="HS256")

    # -------- Basic validation ----------
    if part_size_mb < 5 or part_size_mb > 256:
        raise HTTPException(400, "part_size_mb must be between 5 and 256")
    part_size = part_size_mb * 1024 * 1024

    tenant_id = key.tenant_id
    user_id = key.user_id
    if not user_id:
        raise HTTPException(400, "This API key is not associated with a user.")

    filename = file.filename or "file.bin"
    content_type = (file.content_type or "application/octet-stream").split(";")[0].strip()

    bucket, visibility = _choose_bucket_and_visibility(asset_kind, target_bucket)
    owner = owner_id or user_id
    object_key = _build_object_key(tenant_id=tenant_id, _owner_id=owner, _asset_kind=asset_kind, filename=filename)

    # -------- Create FileAsset + UploadSession (status=open) ----------
    fa = FileAsset(
        tenant_id=tenant_id,
        user_id=user_id,
        bucket=bucket,
        object_key=object_key,
        asset_kind=asset_kind,
        visibility=visibility,
        parent_id=None,
        content_type=content_type,
        status="open",
        metadata_json={"filename": filename, "owner_id": owner},
    )
    session.add(fa)
    await session.flush()  # assigns fa.id

    us = UploadSession(
        tenant_id=tenant_id,
        user_id=user_id,
        file_id=fa.id,
        bucket=bucket,
        object_key=object_key,
        upload_id="",  # set after create_multipart_upload
        size_hint=None,
        expires_at=utcnow() + datetime.timedelta(minutes=30),
        status="open",
    )
    session.add(us)
    await session.flush()

    s3 = _s3_client("internal")
    _ensure_bucket(s3, bucket)

    # -------- Multipart: create + upload parts ----------
    try:
        create = s3.create_multipart_upload(
            Bucket=bucket,
            Key=object_key,
            ContentType=content_type,
        )
        upload_id = create["UploadId"]
        us.upload_id = upload_id
        await session.commit()

        parts = []
        part_number = 1
        total_size = 0

        # Read from UploadFile in chunks (async I/O)
        while True:
            chunk = await file.read(part_size)
            if not chunk:
                break
            resp = s3.upload_part(
                Bucket=bucket,
                Key=object_key,
                UploadId=upload_id,
                PartNumber=part_number,
                Body=chunk,
            )
            etag = (resp.get("ETag") or "").strip('"')
            if not etag:
                raise HTTPException(502, f"Missing ETag for part {part_number}")
            parts.append({"ETag": etag, "PartNumber": part_number})
            total_size += len(chunk)
            part_number += 1

        if not parts:
            # No content → abort and return 400
            try:
                s3.abort_multipart_upload(Bucket=bucket, Key=object_key, UploadId=upload_id)
            except Exception:
                pass
            us.status = "aborted"
            fa.status = "aborted"
            await session.commit()
            raise HTTPException(400, "Empty file")

        parts_sorted = sorted(parts, key=lambda x: x["PartNumber"])
        comp = s3.complete_multipart_upload(
            Bucket=bucket,
            Key=object_key,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts_sorted},
        )

        # -------- Update DB: completed ----------
        fa.status = "completed"
        fa.completed_at = utcnow()
        fa.size_bytes = int(total_size)
        # Try to enrich from head_object
        try:
            head = s3.head_object(Bucket=bucket, Key=object_key)
            fa.etag = (head.get("ETag") or "").strip('"') or fa.etag
            if not fa.size_bytes:
                fa.size_bytes = int(head.get("ContentLength") or 0)
        except Exception:
            fa.etag = (comp.get("ETag") or "").strip('"') or fa.etag

        us.status = "completed"
        await session.commit()

    except Exception as e:
        # On failure: abort S3 and mark as aborted
        try:
            if us.upload_id:
                s3.abort_multipart_upload(Bucket=bucket, Key=object_key, UploadId=us.upload_id)
        except Exception:
            pass
        us.status = "aborted"
        fa.status = "aborted"
        await session.commit()
        raise HTTPException(502, f"Multipart upload failed: {e}")

    # -------- Response payload ----------
    download_url = str(
        request.url_for("stream_file_content", file_id=fa.id).include_query_params(
            disposition="attachment",
            filename=(fa.metadata_json or {}).get("filename") or os.path.basename(object_key) or "file.bin",
        )
    )

    out = {
        "file_id": fa.id,
        "bucket": bucket,
        "object_key": object_key,
        "visibility": visibility,
        "content_type": content_type,
        "filename": filename,
        "size_bytes": int(fa.size_bytes or 0),
        "etag": fa.etag,
        "download_url": download_url,  # requires X-API-Key to access
    }

    # Optional: public, time-boxed share link
    if make_share_link_minutes and make_share_link_minutes > 0:
        tok = _mint_download_token(file_id=fa.id, user_id=user_id, minutes=int(make_share_link_minutes))
        public_base = (os.getenv("PUBLIC_BASE") or "").rstrip("/")
        share = (f"{public_base}/dl/{tok}") if public_base else f"/dl/{tok}"
        out["share_link"] = share
        out["share_expires_minutes"] = int(make_share_link_minutes)

    return out


@router.post(
    "/functions/{slug_or_id}/run",
    summary="Run a function (returns the final result only; no SSE to the client)",
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "examples": {
                        "smoke_text": {
                            "summary": "Text echo",
                            "value": {"inputs": {"text": "Hello Functory!", "repeat": 2}, "max_tokens": 1000}
                        },
                        "smoke_image": {
                            "summary": "Image enhancer",
                            "value": {"inputs": {"image_url": "https://example.com/cat.jpg", "strength": 0.6}, "max_tokens": 2000}
                        }
                    }
                }
            }
        }
    },
    responses={
        200: {
            "description": "Final result of the run.",
            "content": {
                "application/json": {
                    "examples": {
                        "smoke_json_result": {
                            "summary": "JSON result",
                            "value": {"result": "Hello Functory! Hello Functory!", "cost_tokens": 12}
                        },
                        "smoke_s3file_result": {
                            "summary": "S3-file result (compacted)",
                            "value": {"_type": "s3file", "url": "/v0/s3/fa_123/content?disposition=attachment&filename=out.png", "size": 20480, "sha256": "abc123...", "name": "out.png"}
                        }
                    }
                }
            }
        },
        401: {"description": "Missing or invalid API key."},
        502: {"description": "Gateway stream ended without a final payload / upstream error."}
    }
)
async def run_function(
    slug_or_id: str,
    body: RunRequest = Body(..., description="Simple execution payload: inputs + options (server streams internally; client gets only the final result)"),
    request: Request = None,
    session: AsyncSession = Depends(get_session),
    key: ApiKey = Depends(_require_api_key),
    as_: Optional[str] = Query(None, alias="as", pattern="^(json|download|inline)$", description="Choose `json` (default), `download` (Content-Disposition: attachment) or `inline`."),
    accept: Optional[str] = Header(None),
):
    if _gateway_submit_handler is None:
        raise HTTPException(
            status_code=501,
            detail="Gateway submit handler not importable. Ensure apis.gateway_api.local_submit exists."
        )

    # Resolve function + version
    fn, last_ver = await _resolve_function_by_slug_or_id(session, slug_or_id)

    # Map to the payload expected by the gateway
    forward: Dict[str, Any] = {
        "only_main": True,
        "main_args": [],
        "main_kwargs": dict(body.inputs or {}),
        "max_tokens": body.max_tokens,
        "function_id": getattr(fn, "id", None),
    }
    if last_ver is not None:
        forward["function_version_id"] = getattr(last_ver, "id", None)

    # Retrieve the raw key exactly as sent by the client
    raw_key = getattr(key, "raw", None) or _extract_full_api_key_from_request(request)
    if not raw_key:
        raise HTTPException(status_code=401, detail="API key missing on request")

    # ---- Appel gateway : on STREAM en interne pour récolter tout, mais on NE STREAM PAS au client.
    resp = await _gateway_submit_handler(
        body=forward,
        stream=True,                 # ⬅️ streaming côté serveur uniquement
        editor_pid_qs=None,
        x_api_key=raw_key,
        authorization=None,
        key_auth=key,
        session=session,
        request=request,
    )

    # ---- Unifier en un "final payload" exploitable
    async def _collect_sse_text_from_streaming_response(sr: StreamingResponse) -> str:
        buf = []
        # Starlette: StreamingResponse expose body_iterator
        async for chunk in sr.body_iterator:
            try:
                buf.append(chunk.decode("utf-8", errors="ignore"))
            except Exception:
                # chunk peut être bytes ou str; on gère au mieux
                if isinstance(chunk, str):
                    buf.append(chunk)
        return "".join(buf)

    # Cas 1 : la gateway renvoie un StreamingResponse (cas SSE)
    if isinstance(resp, StreamingResponse):
        sse_text = await _collect_sse_text_from_streaming_response(resp)
        # On tente d'extraire directement le function_return (robuste: SSE/JSON/échappé)
        fr = extract_function_return(sse_text)
        if fr is not None:
            # Si l’utilisateur veut le binaire et que fr est un s3file → stream
            wants_bin, disp = _wants_binary_download(as_, accept)
            s3d = _extract_s3_desc(fr)
            if wants_bin and s3d and s3d.get("bucket") and s3d.get("key"):
                return await _stream_file_from_bucket_key(
                    bucket=s3d["bucket"], object_key=s3d["key"],
                    filename=s3d.get("name"), disposition=disp,
                    session=session, key=key,
                )
            return await _finalize_result_for_client(fr, request, session, key)
        # Sinon, on parse le dump SSE pour récupérer le dernier "final"
        parsed = parse_sse_dump(sse_text)
        finals = parsed.get("finals") or []
        if finals:
            last_final = finals[-1]
            fr2 = extract_function_return(last_final)
            if fr2 is not None:
                wants_bin, disp = _wants_binary_download(as_, accept)
                s3d = _extract_s3_desc(fr2)
                if wants_bin and s3d and s3d.get("bucket") and s3d.get("key"):
                    return await _stream_file_from_bucket_key(
                        bucket=s3d["bucket"], object_key=s3d["key"],
                        filename=s3d.get("name"), disposition=disp,
                        session=session, key=key,
                    )
                return await _finalize_result_for_client(fr2, request, session, key)
            # fallback: renvoyer 'result' si présent, sinon le final brut
            if isinstance(last_final, dict) and "result" in last_final:
                val = last_final["result"]
            else:
                val = last_final
            wants_bin, disp = _wants_binary_download(as_, accept)
            s3d = _extract_s3_desc(val)
            if wants_bin and s3d and s3d.get("bucket") and s3d.get("key"):
                return await _stream_file_from_bucket_key(
                    bucket=s3d["bucket"], object_key=s3d["key"],
                    filename=s3d.get("name"), disposition=disp,
                    session=session, key=key,
                )
            return await _finalize_result_for_client(val, request, session, key)
        raise HTTPException(502, "Gateway stream ended without a final payload")

    # Cas 2 : la gateway renvoie une Response (non-stream) → on lit le body
    if isinstance(resp, Response):
        body_bytes = getattr(resp, "body", b"") or b""
        try:
            payload = json.loads(body_bytes.decode("utf-8", errors="ignore"))
        except Exception:
            payload = body_bytes.decode("utf-8", errors="ignore")
        fr = extract_function_return(payload)
        if fr is not None:
            wants_bin, disp = _wants_binary_download(as_, accept)
            s3d = _extract_s3_desc(fr)
            if wants_bin and s3d and s3d.get("bucket") and s3d.get("key"):
                return await _stream_file_from_bucket_key(
                    bucket=s3d["bucket"], object_key=s3d["key"],
                    filename=s3d.get("name"), disposition=disp,
                    session=session, key=key,
                )
            return await _finalize_result_for_client(fr, request, session, key)
        # fallback raisonnable
        wants_bin, disp = _wants_binary_download(as_, accept)
        s3d = _extract_s3_desc(payload) if isinstance(payload, dict) else None
        if wants_bin and s3d and s3d.get("bucket") and s3d.get("key"):
            return await _stream_file_from_bucket_key(
                bucket=s3d["bucket"], object_key=s3d["key"],
                filename=s3d.get("name"), disposition=disp,
                session=session, key=key,
            )
        return await _finalize_result_for_client(payload, request, session, key)

    # Cas 3 : dict/objet python direct
    fr = extract_function_return(resp)
    if fr is not None:
        wants_bin, disp = _wants_binary_download(as_, accept)
        s3d = _extract_s3_desc(fr)
        if wants_bin and s3d and s3d.get("bucket") and s3d.get("key"):
            return await _stream_file_from_bucket_key(
                bucket=s3d["bucket"], object_key=s3d["key"],
                filename=s3d.get("name"), disposition=disp,
                session=session, key=key,
            )
        return await _finalize_result_for_client(fr, request, session, key)
    wants_bin, disp = _wants_binary_download(as_, accept)
    s3d = _extract_s3_desc(resp) if isinstance(resp, dict) else None
    if wants_bin and s3d and s3d.get("bucket") and s3d.get("key"):
        return await _stream_file_from_bucket_key(
            bucket=s3d["bucket"], object_key=s3d["key"],
            filename=s3d.get("name"), disposition=disp,
            session=session, key=key,
        )
    return await _finalize_result_for_client(resp, request, session, key)
