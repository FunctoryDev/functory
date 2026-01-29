# apis/gateway_api.py
from __future__ import annotations

import os
import re
from datetime import timedelta
import uuid
import ipaddress
from typing import Optional, Dict, Any, List, Tuple
import time, math, asyncio, json

import httpx
from fastapi import APIRouter, HTTPException, Header, Body, Query, Request, Depends
from fastapi.responses import JSONResponse, StreamingResponse

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from apis.s3_api import make_file_link_from_path, complete_multipart_from_manifest
from apis import modal_bridge

# Dépendances / settings de ton app (même style que s3_api.py)
from core import SETTINGS, dep_api_key, ApiKey, Function, FunctionVersion


router = APIRouter(tags=["gateway"])

from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from core import (
    SETTINGS, dep_api_key, ApiKey,
    SessionLocal, get_session,
    Run, FileAsset, Function, FunctionMonetization,   # <-- ajoute FunctionMonetization
    utcnow, emit_event, seconds_between, charge_run_tokens_if_needed,
    tokens_cost_for_seconds,
    settle_monetization_for_run,                      # <-- si tu appelles le règlement monétisation au finish
)

# NEW: direct SDK streaming for Modal (no HTTP requests)
try:
    # chemin réel du fichier fourni: scripts/modal_sdk_stream.py
    from scripts.modal_sdk_stream_gemini import modal_stream_events
except Exception:
    # Si l'import échoue (pas de SDK / fichier manquant), on reste sur le bridge historique
    modal_stream_events = None

# NEW: free tokens IP + hash utils
from core import DemoToken, AnonIpAllowance, hash_ip, hash_ua, hash_api_key

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError
import asyncio, io, base64, zipfile, os
import threading, queue

# NEW – utils pour logs
import tempfile, hashlib, pathlib
try:
    from minio import Minio  # pip install minio
except Exception:
    Minio = None

from jose import jwt  # NEW: pour signer les liens /dl/{token}
from starlette.datastructures import URL

from datetime import timedelta

# --- DL LINKS CONFIG ---------------------------------------------------------
# Secret JWT pour signer les liens /dl/{token}/content
# (prends-le depuis ENV si possible)
DOWNLOAD_JWT_SECRET = (
    os.getenv("DOWNLOAD_JWT_SECRET")
    or getattr(SETTINGS, "download_jwt_secret", None)
    or os.getenv("JWT_SECRET")
    or "change-me-in-prod"
)
# TTL des liens (secondes)
DOWNLOAD_JWT_TTL_SECONDS = int(os.getenv("DOWNLOAD_JWT_TTL_SECONDS", "900") or "900")


# --- Rewriter: remappe les descripteurs S3 (tmp/public/private) vers un lien /dl/{token}/content
from typing import Any  # si pas déjà importé

async def _rewrite_output_urls_for_client(
    session: AsyncSession,
    key: ApiKey,
    request: Optional[Request],
    payload: Any,
) -> Any:
    async def _rewrite(x: Any) -> Any:
        # Dictionnaires : on détecte les formes usuelles d'un "fichier S3"
        if isinstance(x, dict):
            bucket = None
            objkey = None
            # Formes tolérées
            if isinstance(x.get("bucket"), str) and isinstance(x.get("key"), str):
                bucket, objkey = x["bucket"], x["key"]
            elif isinstance(x.get("s3_bucket"), str) and isinstance(x.get("s3_key"), str):
                bucket, objkey = x["s3_bucket"], x["s3_key"]
            elif isinstance(x.get("bucket"), str) and isinstance(x.get("object_key"), str):
                bucket, objkey = x["bucket"], x["object_key"]

            if bucket in ("tmp", "public", "private") and isinstance(objkey, str):
                try:
                    filename = x.get("filename") or x.get("name") or os.path.basename(objkey)
                    link = await make_file_link_from_path(
                        path=f"{bucket}/{objkey}",
                        session=session,
                        key=key,
                        presign=True,
                        minutes=PRESIGN_TTL_MINUTES,
                        disposition="attachment",
                        filename=filename,
                        request=request,
                    )
                    out = dict(x)  # on conserve les autres champs
                    out["_type"] = out.get("_type") or "s3file"
                    out["bucket"] = bucket
                    out["key"] = objkey
                    out["url"] = f"s3://{bucket}/{objkey}"          # canonique
                    out["presigned_url"] = str(link.get("url") or "")  # lien public propre (/dl/{token}/content)
                    return out
                except Exception:
                    return x
            # Sinon, recursion
            return {k: await _rewrite(v) for k, v in x.items()}

        # Listes / tuples
        if isinstance(x, (list, tuple)):
            return type(x)([await _rewrite(v) for v in x])

        # Autres types inchangés
        return x

    return await _rewrite(payload)

### Interraction avec S3

def _s3_client_internal():
    """
    Client S3 interne (MinIO) pour lecture serveur->serveur.
    Aligné sur apis/s3_api._s3_client(purpose="internal").
    """
    endpoint = os.getenv("MINIO_INTERNAL_ENDPOINT",
              os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000"))
    region   = os.getenv("S3_REGION", "us-east-1")
    ak       = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    sk       = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    use_ssl  = endpoint.lower().startswith("https://")
    # Vérif TLS configurable comme dans s3_api.py
    verify_tls = (os.getenv("S3_VERIFY", "true").lower() in ("1","true","yes","on")) if use_ssl else False
    cfg = BotoConfig(
        s3={"addressing_style": os.getenv("S3_ADDRESSING_STYLE", "path")},
        retries={"max_attempts": 5, "mode": "standard"},
        connect_timeout=10, read_timeout=300,
    )
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=region,
        aws_access_key_id=ak,
        aws_secret_access_key=sk,
        use_ssl=use_ssl,
        verify=verify_tls,
        config=cfg,
    )

async def _list_objects_all(s3, bucket: str, prefix: str) -> list[dict]:
    """Liste tous les objets sous prefix (clé, taille, ETag, LastModified)."""
    loop = asyncio.get_running_loop()
    def _do():
        paginator = s3.get_paginator("list_objects_v2")
        out = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for c in page.get("Contents", []):
                out.append(c)
        return out
    return await loop.run_in_executor(None, _do)

async def _get_object_bytes(s3, bucket: str, key: str) -> bytes:
    loop = asyncio.get_running_loop()
    def _do():
        obj = s3.get_object(Bucket=bucket, Key=key)
        try:
            return obj["Body"].read()
        finally:
            try:
                obj["Body"].close()
            except Exception:
                pass
    return await loop.run_in_executor(None, _do)

async def _load_bundle_from_function_ref(
    session: AsyncSession,
    *,
    function_id: str | None = None,
    function_version_id: str | None = None,
) -> tuple[str, str]:
    """
    Charge depuis la dernière FunctionVersion (ou FV donnée) :
    - Construit un ZIP mémoire contenant tous les fichiers sous storage.prefix
    - Retourne (bundle_zip_b64, entrypoint)
    """
    # 1) Résoudre la FunctionVersion
    fv = None
    if function_version_id:
        fv = (await session.execute(
            select(FunctionVersion).where(FunctionVersion.id == function_version_id)
        )).scalars().first()
        if not fv:
            raise HTTPException(404, f"FunctionVersion {function_version_id!r} not found")
    else:
        if not function_id:
            raise HTTPException(400, "Missing function_id or function_version_id")
        # On prend la dernière version par version DESC (format yyyymmdd-hhmmss)
        fv = (await session.execute(
            select(FunctionVersion)
            .where(FunctionVersion.function_id == function_id)
            .order_by(FunctionVersion.version.desc())
        )).scalars().first()
        if not fv:
            raise HTTPException(404, f"No versions found for function {function_id!r}")

    manifest = fv.manifest or {}
    storage  = manifest.get("storage") or {}
    bucket   = storage.get("bucket")
    prefix   = (storage.get("prefix") or "").lstrip("/")
    entry    = storage.get("entrypoint") or "main.py"
    if not (bucket and prefix):
        raise HTTPException(500, "FunctionVersion manifest.storage is incomplete (bucket/prefix missing)")

    # 2) Lister & récupérer les objets S3 sous le prefix
    s3 = _s3_client_internal()
    objs = await _list_objects_all(s3, bucket, prefix)
    if not objs:
        raise HTTPException(404, f"No objects under s3://{bucket}/{prefix}")

    # 3) Construire le ZIP en mémoire
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for o in objs:
            key = o.get("Key")
            if not key or not key.startswith(prefix):
                continue
            rel = key[len(prefix):].lstrip("/")
            if not rel or rel.endswith("/"):
                continue
            data = await _get_object_bytes(s3, bucket, key)
            zf.writestr(rel, data)

    bundle_b64 = base64.b64encode(bio.getvalue()).decode("ascii")
    return bundle_b64, entry

# ============================ CONFIG =========================================

def _get(name: str, default: Optional[str] = None) -> Optional[str]:
    # Priorité ENV, puis SETTINGS, sinon default
    if os.getenv(name) is not None:
        return os.getenv(name)
    return getattr(SETTINGS, name.lower(), default) if hasattr(SETTINGS, name.lower()) else default

SERVER_BASE = (_get("SK_SERVER_BASE", "http://localhost:8787") or "").rstrip("/")
SERVER_MODE = (_get("SK_SERVER_MODE", "gateway") or "gateway").strip().lower()
if SERVER_MODE not in ("gateway", "direct"):
    SERVER_MODE = "gateway"

TRUSTED_CIDRS = [c.strip() for c in (_get("SK_SIDECAR_TRUSTED_CIDRS", "") or "").split(",") if c.strip()]
HTTP_TIMEOUT = float(_get("SK_HTTP_TIMEOUT", "180") or "180")
HTTP_RETRIES = int(_get("SK_HTTP_RETRIES", "2") or "2")

# === EXECUTOR ROUTING ===
EXECUTOR_DEFAULT = (_get("EXECUTOR_DEFAULT", "cluster") or "cluster").strip().lower()
MODAL_ENDPOINT_URL = _get("MODAL_ENDPOINT_URL")  # ex: https://xxx.modal.run/...
MODAL_AUTH_HEADER = _get("MODAL_AUTH_HEADER", "Authorization")
MODAL_AUTH_VALUE  = _get("MODAL_AUTH_VALUE")
MODAL_HEADERS_JSON = _get("MODAL_HEADERS_JSON")  # JSON dict optionnel

# --- NEW: pont Modal local (appel via SDK / ton script) ---
try:
    # runner synchrone (réponse JSON) + runner streaming (SSE)
    from apis.modal_bridge import (
        run_modal_bundle as _modal_run_local,
        stream_modal_bundle as _modal_stream_local,
    )
except Exception:
    _modal_run_local = None
    _modal_stream_local = None

def _resolve_executor(request: Optional[Request], body: dict) -> str:
    # Priorité: ?backend=… > Header X-Executor > body.executor > EXECUTOR_DEFAULT
    try:
        q = (request.query_params.get("backend") if request else None)
    except Exception:
        q = None
    h = (request.headers.get("X-Executor") if request else None)
    b = (body.get("executor") if isinstance(body, dict) else None)
    ex = (q or h or b or EXECUTOR_DEFAULT or "cluster").strip().lower()
    return "modal" if ex == "modal" else "cluster"

def _modal_headers(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    import json as _json
    h: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if MODAL_AUTH_VALUE:
        h[MODAL_AUTH_HEADER] = MODAL_AUTH_VALUE
    if MODAL_HEADERS_JSON:
        try:
            h.update(_json.loads(MODAL_HEADERS_JSON))
        except Exception:
            pass
    if extra:
        h.update(extra)
    return h

async def _forward_external_json(
    method: str,
    url: str,
    *,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    # Appel générique (Modal ou autre) en JSON
    hdrs = _modal_headers()
    if extra_headers:
        hdrs.update(extra_headers)
    r = await _http_request(method, url, headers=hdrs, json_body=body or {}, params=params)
    ct = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= r.status_code < 300:
        if ct == "application/json":
            return await _filter_json_async(r.json())
        return {"ok": True, "value": await _filter_text_async(r.text)}
    try:
        detail = r.json()
    except Exception:
        detail = r.text
    if isinstance(detail, dict):
        detail = await _filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await _filter_text_async(detail)
    raise HTTPException(status_code=r.status_code, detail=detail)

async def _forward_external_stream(
    method: str,
    url: str,
    *,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
    tenant_id: Optional[str] = None,
    user_id: Optional[str] = None,
    extra_headers: Optional[Dict[str, str]] = None,
    key_auth: Optional[ApiKey] = None,
    request: Optional[Request] = None,
) -> StreamingResponse:
    # Copie de _forward_stream mais vers une URL absolue (Modal)
    timeout = httpx.Timeout(connect=30.0, write=30.0, pool=30.0, read=None)
    do_filter = STREAM_FILTER_ENABLED          # legacy: no per-chunk filtering
    parse_sse = True           # keep failure detection
    headers = _modal_headers({
        "Accept": "text/event-stream",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    })
    if extra_headers:
        headers.update(extra_headers)
    async def _gen():
        first = True
        sse_buf = ""
        saw_failed = False
        recorder = _RunLogRecorder(run_id, tenant_id=tenant_id, user_id=user_id, async_writer=STREAM_ASYNC_LOGS_ENABLED) if run_id else None
        bytes_since_yield = 0
        try:
            limits = httpx.Limits(max_connections=100, max_keepalive_connections=20)
            async with httpx.AsyncClient(timeout=timeout, http2=False, limits=limits) as client:
                async with client.stream(method, url, headers=headers, json=body or {}, params=params) as r:
                    # ⛔️ Si Modal renvoie une erreur, expose-la tout de suite
                    if r.status_code >= 400:
                        try:
                            detail = await r.json()
                        except Exception:
                            detail = await r.text()
                        raise HTTPException(status_code=r.status_code, detail=detail)
                    async for chunk in r.aiter_bytes(chunk_size=STREAM_CHUNK_SIZE):
                        if first and run_id and tenant_id:
                            first = False
                            async with SessionLocal() as s:
                                await _mark_started(s, run_id, tenant_id)
                        if not chunk:
                            continue
                        # Optionnel: parse SSE (léger) UNIQUEMENT si activé
                        if parse_sse:
                            try:
                                sse_buf += chunk.decode("utf-8", "ignore")
                                while "\n\n" in sse_buf:
                                    block, sse_buf = sse_buf.split("\n\n", 1)
                                    if "data:" not in block:
                                        continue
                                    # fast-path: on évite json.loads; on cherche le motif brut
                                    if '"stage":"error"' in block and '"msg":"[run] failed"' in block:
                                        saw_failed = True
                            except Exception:
                                pass
                        # Optionnel: filtrage texte (coûteux) → désactivable
                        out_chunk = chunk
                        if do_filter:
                            try:
                                txt = chunk.decode("utf-8", "ignore")
                                if txt:
                                    out_chunk = (await _filter_text_async(txt)).encode("utf-8")
                            except Exception:
                                out_chunk = chunk
                        # Logs (thread) + éventuels checkpoints
                        if recorder:
                            try:
                                recorder.enqueue(out_chunk)
                                recorder.maybe_checkpoint()
                            except Exception:
                                pass
                        # Renvoi au client sans copies inutiles
                        yield out_chunk
                        # ⚖️ Cooperative yield pour ne pas bloquer l'event loop
                        bytes_since_yield += len(out_chunk)
                        if bytes_since_yield >= STREAM_YIELD_EVERY_BYTES:
                            bytes_since_yield = 0
                            await asyncio.sleep(0)
            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception:
                    pass
            if run_id and tenant_id:
                async with SessionLocal() as s:
                    await _mark_finished(s, run_id, tenant_id, ok=not saw_failed, error=(None if not saw_failed else "[run] failed"))
        except (httpx.ConnectError, httpx.ReadTimeout) as e:
            if recorder:
                try: await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception: pass
            if run_id and tenant_id:
                async with SessionLocal() as s:
                    await _mark_finished(s, run_id, tenant_id, ok=False, error=str(e))
            raise HTTPException(status_code=502, detail=f"External stream error: {e}")
    headers_out = {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        "Pragma": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
    return StreamingResponse(_gen(), media_type="text/event-stream", headers=headers_out)

# ============================ LOGS CONFIG =====================================

## NEW – Mode démo (fallback sans clé)
DEMO_ENABLED = (_get("GATEWAY_IP_DEMO_ENABLED", "true") or "true").lower() in ("1","true","yes","on")
DEMO_UPSTREAM_API_KEY = os.getenv("DEMO_UPSTREAM_API_KEY")  # clé complète "<prefix>.<secret>" pour relayer upstream

RUN_LOGS_FLUSH_INTERVAL_SECONDS = int(_get("RUN_LOGS_FLUSH_INTERVAL_SECONDS", "0") or "0")
RUN_LOGS_KEEP_CHECKPOINTS = (_get("RUN_LOGS_KEEP_CHECKPOINTS", "false") or "false").lower() in ("1", "true", "yes", "on")

LOGS_BACKEND = (_get("RUN_LOGS_BACKEND", "minio") or "minio").lower()  # minio|local
RUN_LOGS_PREFIX = (_get("RUN_LOGS_PREFIX", "runs") or "runs").strip("/")

# MinIO / S3 compat
MINIO_ENDPOINT = _get("MINIO_ENDPOINT")          # ex: "minio:9000" ou "localhost:9000"
MINIO_SECURE = (_get("MINIO_SECURE", "false") or "false").lower() in ("1", "true", "yes", "on")
MINIO_ACCESS_KEY = _get("MINIO_ACCESS_KEY")
MINIO_SECRET_KEY = _get("MINIO_SECRET_KEY")
MINIO_BUCKET = "private"

# Fallback local
LOGS_LOCAL_DIR = pathlib.Path(_get("RUN_LOGS_LOCAL_DIR", "/tmp/run-logs")).resolve()
LOGS_LOCAL_DIR.mkdir(parents=True, exist_ok=True)

# ============================ STREAM TUNABLES =================================
# ⚙️  Flags runtime (ENV ou SETTINGS) pour alléger le CPU pendant le streaming
#   - SK_STREAM_FILTER:      on/off → applique _filter_text_async sur chaque chunk
#   - SK_STREAM_PARSE_SSE:   on/off → parse SSE pour détecter "[run] failed"
#   - SK_STREAM_ASYNC_LOGS:  on/off → spool des logs dans un thread séparé
#   - SK_STREAM_CHUNK_SIZE:  taille des chunks réseau (bytes) côté httpx
STREAM_FILTER_ENABLED      = (_get("SK_STREAM_FILTER", "on") or "on").lower() in ("1","true","on","yes")
STREAM_PARSE_SSE_ENABLED   = (_get("SK_STREAM_PARSE_SSE", "on") or "on").lower() in ("1","true","on","yes")
STREAM_ASYNC_LOGS_ENABLED  = (_get("SK_STREAM_ASYNC_LOGS", "on") or "on").lower() in ("1","true","on","yes")
try:
    STREAM_CHUNK_SIZE      = int(_get("SK_STREAM_CHUNK_SIZE", "65536") or "65536")
except Exception:
    STREAM_CHUNK_SIZE      = 65536

# Nouvelles options anti-blocage
STREAM_DROP_ON_BACKPRESSURE = (_get("SK_STREAM_DROP_ON_BACKPRESSURE", "on") or "on").lower() in ("1","true","on","yes")
try:
    STREAM_YIELD_EVERY_BYTES = int(_get("SK_STREAM_YIELD_EVERY", "524288") or "524288")  # 512 KiB
except Exception:
    STREAM_YIELD_EVERY_BYTES = 524288

# --- Injection de liens présignés pour les FilePath logiques -----------------
# TTL par défaut des URLs présignées (minutes)
try:
    PRESIGN_TTL_MINUTES = int(os.getenv("SK_FILES_PRESIGN_MINUTES", "60") or "60")
except Exception:
    PRESIGN_TTL_MINUTES = 60

def _is_logical_path(s: str) -> bool:
    try:
        s = (s or "").strip()
        return s.startswith("tmp/") or s.startswith("public/") or s.startswith("private/")
    except Exception:
        return False

async def _presign_from_logical_path(
    *,
    session: AsyncSession,
    key: ApiKey,
    logical_path: str,
    minutes: int = PRESIGN_TTL_MINUTES,
    disposition: str = "attachment",
    filename: str | None = None,
    request: Request | None = None,
) -> str:
    """
    Appelle la fonction centrale `make_file_link_from_path` pour obtenir une URL S3 présignée.
    Retourne l'URL directe S3 (string).
    """
    out = await make_file_link_from_path(
        path=logical_path,
        session=session,
        key=key,
        presign=True,
        minutes=minutes,
        disposition=disposition,
        filename=filename,
        request=request,
    )
    return str(out.get("url") or "")

async def _inject_presigned_urls_into_args(
    *,
    body: Dict[str, Any],
    session: AsyncSession,
    key: ApiKey,
    request: Request | None,
) -> Dict[str, Any]:
    """
    Parcourt main_args / main_kwargs et remplace tout marqueur de fichier "logique"
    (ex: 'tmp/...', {'_type':'FilePath','path':...}, {'kind':'tmp','path':...}, etc.)
    par un descripteur {kind:'url', url:'<S3 presign>'}.
    """
    if not isinstance(body, dict):
        return body

    def _combine(kind: str, path: str) -> str:
        p = (path or "").lstrip("/")
        return f"{kind}/{p}" if p else kind

    async def _transform(x):
        # str "tmp/...|public/...|private/..."
        if isinstance(x, str) and _is_logical_path(x):
            u = await _presign_from_logical_path(session=session, key=key, logical_path=x, request=request)
            return {"kind": "url", "url": u, "original_path": x}

        # dicts
        if isinstance(x, dict):
            # _type=FilePath avec path
            try:
                if (x.get("_type","") or "").lower() == "filepath" and isinstance(x.get("path"), str):
                    lp = str(x["path"])
                    if _is_logical_path(lp):
                        u = await _presign_from_logical_path(session=session, key=key, logical_path=lp, request=request)
                        return {"kind": "url", "url": u, "original_path": lp}
            except Exception:
                pass

            # kind = tmp|public|private + path
            try:
                k = (x.get("kind") or "").strip().lower()
                p = x.get("path")
                if k in ("tmp","public","private") and isinstance(p, str):
                    lp = _combine(k, p)
                    u = await _presign_from_logical_path(session=session, key=key, logical_path=lp, request=request)
                    return {"kind": "url", "url": u, "original_path": lp}
            except Exception:
                pass

            # kind = path
            try:
                if (x.get("kind") or "").strip().lower() == "path" and isinstance(x.get("path"), str):
                    lp = str(x["path"])
                    if _is_logical_path(lp):
                        u = await _presign_from_logical_path(session=session, key=key, logical_path=lp, request=request)
                        return {"kind": "url", "url": u, "original_path": lp}
            except Exception:
                pass

            # Sinon: descendre récursivement
            out = {}
            for k2, v2 in x.items():
                out[k2] = await _transform(v2)
            return out

        # list/tuple
        if isinstance(x, (list, tuple)):
            return type(x)([await _transform(v) for v in x])

        # Pas concerné
        return x

    # Patch main_args / main_kwargs si présents
    nb = dict(body)
    if isinstance(nb.get("main_args"), list):
        nb["main_args"] = await _transform(nb["main_args"])
    if isinstance(nb.get("main_kwargs"), dict):
        nb["main_kwargs"] = await _transform(nb["main_kwargs"])
    return nb


def _minio_endpoint_and_secure() -> tuple[str, bool]:
    """
    Normalise l’endpoint pour le client Minio:
    - accepte "host:port" OU "http(s)://host:port"
    - détermine 'secure' via le schéma si présent, sinon via MINIO_SECURE
    """
    ep = os.getenv("MINIO_INTERNAL_ENDPOINT", os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000")) or ""
    secure = MINIO_SECURE
    host = ep
    if "://" in ep:
        from urllib.parse import urlparse
        u = urlparse(ep)
        host = u.netloc or u.path  # support "http://localhost:9000"
        secure = (u.scheme.lower() == "https")
    return host, secure

def _xsk_headers_for(key: ApiKey, body: Optional[Dict[str, Any]]) -> Dict[str, str]:
    """
    Construit les headers X-SK-* à partir de l'ApiKey et (optionnel) body.output.
    Priorité côté executor : headers > body.output.
    """
    out = {}
    if isinstance(body, dict):
        out = body.get("output") or {}
    target = (out.get("target") or out.get("target_bucket") or os.getenv("DEFAULT_OUTPUT_TARGET") or "").strip()
    h: Dict[str, str] = {}
    if getattr(key, "tenant_id", None):
        h["X-SK-Tenant-Id"] = key.tenant_id
    if getattr(key, "user_id", None):
        h["X-SK-User-Id"] = key.user_id
    if target:
        h["X-SK-Output-Target"] = target
    return h

def _ensure_modal_env_tokens(mid: str | None, msec: str | None) -> None:
    """
    Place les identifiants Modal dans l'environnement du process si fournis.
    Le SDK Modal (modal.Client()) les lit automatiquement.
    """
    if mid:  os.environ["MODAL_TOKEN_ID"] = str(mid)
    if msec: os.environ["MODAL_TOKEN_SECRET"] = str(msec)

# ============================ OUTPUT FILTER ==================================
# On bascule sur les versions asynchrones
from apis.filter_rules import (
    filter_text_async as _filter_text_async,
    filter_json_async as _filter_json_async,
)





# ============================ HELPERS ========================================

def _ip_allowed(ip: str) -> bool:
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

async def _enforce_trusted_clients(request: Request) -> None:
    client_ip = request.client.host if request.client else "0.0.0.0"
    if not _ip_allowed(client_ip):
        raise HTTPException(403, f"Client IP {client_ip} not allowed")

def _extract_api_key(x_api_key: Optional[str], authorization: Optional[str]) -> Optional[str]:
    """
    Strict: une API key vient de X-API-Key, ou de Authorization: ApiKey <key>.
    Ne *jamais* prendre Bearer <JWT> pour une API key.
    """
    if x_api_key:
        return x_api_key.strip()
    if authorization:
        low = authorization.strip()
        # Schéma explicite
        if low.lower().startswith("apikey "):
            return low.split(" ", 1)[1].strip()
        # ✅ Tolérer Bearer <full_key> si c'est bien une API key Functory (prefix.secret)
        if low.lower().startswith("bearer "):
            cand = low.split(" ", 1)[1].strip()
            if "." in cand:  # sanity check simple
                return cand
    return None

def _base_path(path_gateway: str, path_direct: Optional[str] = None) -> str:
    """Choisit le chemin destination selon SERVER_MODE."""
    if SERVER_MODE == "gateway":
        return path_gateway
    # Fallback: remap "/gateway" → "/api/v0" si non fourni
    if path_direct is None:
        if path_gateway.startswith("/gateway"):
            return "/api/v0" + path_gateway[len("/gateway"):]
        return path_gateway
    return path_direct

async def _http_request(
    method: str,
    url: str,
    *,
    headers: Dict[str, str],
    json_body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> httpx.Response:
    last_exc: Optional[Exception] = None
    for attempt in range(HTTP_RETRIES + 1):
        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
                r = await c.request(method, url, headers=headers, json=json_body, params=params)
                return r
        except (httpx.ConnectError, httpx.ReadTimeout) as e:
            last_exc = e
            if attempt >= HTTP_RETRIES:
                break
    raise HTTPException(status_code=502, detail=f"Upstream error: {str(last_exc) if last_exc else 'Unknown'}")

async def _forward_json(
    method: str,
    path: str,
    *,
    api_key: str,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    parent_run: Optional[str] = None,
    affinity: Optional[str] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    headers = {
        "X-API-Key": api_key,
        "X-Parent-Run-Id": parent_run or "",
        "X-Affinity-Group": affinity or "",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    url = f"{SERVER_BASE}{path}"
    r = await _http_request(method, url, headers=headers, json_body=body or {}, params=params)
    ct = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= r.status_code < 300:
        if ct == "application/json":
            return await _filter_json_async(r.json())
        return {"ok": True, "value": await _filter_text_async(r.text)}
    try:
        detail = r.json()
    except Exception:
        detail = r.text
    # Filtrer aussi les erreurs pour éviter les fuites
    if isinstance(detail, dict):
        detail = await _filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await _filter_text_async(detail)
    raise HTTPException(status_code=r.status_code, detail=detail)

async def _forward_stream(
    method: str,
    path: str,
    *,
    api_key: str,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    parent_run: Optional[str] = None,
    affinity: Optional[str] = None,
    run_id: Optional[str] = None,
    tenant_id: Optional[str] = None,
    user_id: Optional[str] = None,
    extra_headers: Optional[Dict[str, str]] = None,
    # AJOUTS pour la réécriture d'URL dans le flux SSE
    key_auth: Optional[ApiKey] = None,
    request: Optional[Request] = None,
) -> StreamingResponse:
    headers = {
        "X-API-Key": api_key,
        "X-Parent-Run-Id": parent_run or "",
        "X-Affinity-Group": affinity or "",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    }
    if extra_headers:
        headers.update(extra_headers)
    url = f"{SERVER_BASE}{path}"
    timeout = httpx.Timeout(connect=30.0, write=30.0, pool=30.0, read=None)
    do_filter = STREAM_FILTER_ENABLED
    parse_sse = STREAM_PARSE_SSE_ENABLED

    # --- helper: réécrit les "data: {...}" JSON d'un bloc SSE avec nos URLs courtes /s3/<id>/content
    async def _rewrite_sse_block(block_text: str) -> Optional[str]:
        """
        Prend un bloc SSE (sans la ligne blanche terminale), reconstruit
        les lignes `data:` si c'est du JSON, en appliquant _rewrite_output_urls_for_client.
        Conserve event:, id:, retry: si présents.
        Retourne None si aucune modif.
        """
        try:
            lines = block_text.splitlines()
            prefix = [ln for ln in lines if not ln.startswith("data:")]
            data_lines = [ln[5:].lstrip() for ln in lines if ln.startswith("data:")]
            if not data_lines:
                return None
            data_payload = "\n".join(data_lines).strip()
            import json as _json
            obj = _json.loads(data_payload)
            # Utilise le réécrivain JSON déjà utilisé en non-stream
            # (il s'appuie sur make_file_link_from_path pour fabriquer /s3/<id>/content)
            async with SessionLocal() as s:
                obj2 = await _rewrite_output_urls_for_client(s, key_auth, request, obj)  # type: ignore
            # Re-encode compact
            new_json = _json.dumps(obj2, ensure_ascii=False, separators=(",", ":"))
            # Reconstruit le bloc SSE
            rebuilt = ""
            if prefix:
                rebuilt += "".join(p + "\n" for p in prefix)
            rebuilt += "data: " + new_json + "\n"
            return rebuilt
        except Exception:
            return None

    async def _gen():
        first_byte = True
        saw_failed_event = False
        sse_buf = ""  # buffer texte pour regrouper les blocs SSE complets
        recorder = _RunLogRecorder(run_id, tenant_id=tenant_id, user_id=user_id) if run_id else None

        try:
            async with httpx.AsyncClient(timeout=timeout, http2=False) as client:
                async with client.stream(method, url, headers=headers, json=(body or {}), params=params) as r:
                    async for chunk in r.aiter_raw():
                        # Marquer le run comme "started" au tout premier octet reçu
                        if first_byte and run_id and tenant_id:
                            first_byte = False
                            try:
                                async with SessionLocal() as s:
                                    await _mark_started(s, run_id, tenant_id)
                            except Exception as e:
                                # Ne pas casser le stream si le marquage échoue
                                print(f"[run] _mark_started error for run {run_id}: {e}")

                        if not chunk:
                            continue

                        if parse_sse:
                            # On travaille en texte pour reconstituer des blocs SSE entiers
                            try:
                                sse_buf += chunk.decode("utf-8", "ignore").replace("\r\n", "\n")
                                # Tant qu'on a au moins un bloc complet, on traite
                                while "\n\n" in sse_buf:
                                    block, sse_buf = sse_buf.split("\n\n", 1)
                                    if "data:" in block:
                                        # Détection d'échec "best-effort"
                                        if '"stage":"error"' in block and '"msg":"[run] failed"' in block:
                                            saw_failed_event = True
                                        # ➜ tentative de réécriture des URLs dans le JSON du bloc
                                        rewritten = await _rewrite_sse_block(block)
                                        emit_txt = (rewritten if rewritten is not None else block) + "\n\n"
                                    else:
                                        # bloc sans data:, on relaie tel quel
                                        emit_txt = block + "\n\n"
                                    # optional per-block filtering
                                    if do_filter:
                                        try:
                                            emit_txt = await _filter_text_async(emit_txt)
                                        except Exception:
                                            pass
                                    if do_filter:
                                        try:
                                            emit_txt = await _filter_text_async(emit_txt)
                                        except Exception:
                                            pass
                                    out_chunk = emit_txt.encode("utf-8")
                                    if recorder:
                                        try:
                                            recorder.write(out_chunk)
                                            recorder.maybe_checkpoint()
                                        except Exception as e:
                                            print(f"[logs] recorder write/checkpoint error for run {run_id}: {e}")
                                    yield out_chunk
                                continue  # on attend plus d'octets pour finir le prochain bloc
                            except Exception:
                                # En cas de souci de décodage/parse, on tombe en passthrough binaire
                                pass

                        # Pas de parse_sse: passthrough binaire
                        out_chunk = chunk
                        if do_filter:
                            try:
                                txt = chunk.decode("utf-8", "ignore")
                                if txt:
                                    out_chunk = (await _filter_text_async(txt)).encode("utf-8")
                            except Exception:
                                out_chunk = chunk
                        if recorder:
                            try:
                                recorder.write(out_chunk)
                                recorder.maybe_checkpoint()
                            except Exception as e:
                                print(f"[logs] recorder write/checkpoint error for run {run_id}: {e}")
                        yield out_chunk

            # À la fin: s'il reste un fragment dans sse_buf, on l'émet sans le perdre
            if parse_sse and sse_buf:
                try:
                    # Dernière tentative de réécriture si c'est bien un bloc "data:" incomplet
                    # (on l'envoie tel quel de toute façon pour ne rien perdre)
                    tail = sse_buf
                    rewritten = await _rewrite_sse_block(tail)
                    emit_txt = (rewritten if rewritten is not None else tail)
                    if do_filter:
                        try:
                            emit_txt = await _filter_text_async(emit_txt)
                        except Exception:
                            pass
                    if do_filter:
                        try:
                            emit_txt = await _filter_text_async(emit_txt)
                        except Exception:
                            pass
                        out_chunk = chunk
                        if do_filter:
                            try:
                                txt = chunk.decode("utf-8", "ignore")
                                if txt:
                                    out_chunk = (await _filter_text_async(txt)).encode("utf-8")
                            except Exception:
                                out_chunk = chunk
                    if recorder:
                        try:
                            recorder.write(out_chunk)
                            recorder.maybe_checkpoint()
                        except Exception as e:
                            print(f"[logs] recorder write/checkpoint error (tail) for run {run_id}: {e}")
                    yield out_chunk
                except Exception:
                    pass

            # Fin “normale” du stream → finalize logs puis mark finished
            
            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception as e:
                    print(f"[logs] finalize error for run {run_id}: {e}")

            if run_id and tenant_id:
                try:
                    async with SessionLocal() as s:
                        ok_final = not saw_failed_event
                        await _mark_finished(
                            s, run_id, tenant_id,
                            ok=ok_final,
                            error=(None if ok_final else "[run] failed"),
                        )
                except Exception as e:
                    print(f"[run] _mark_finished error for run {run_id}: {e}")

        except (httpx.ConnectError, httpx.ReadTimeout) as e:
            # Sur erreur réseau, on reste strictement aligné avec le fonctionnement existant
            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception as e2:
                    print(f"[logs] finalize (on error) for run {run_id}: {e2}")

            if run_id and tenant_id:
                try:
                    async with SessionLocal() as s:
                        await _mark_finished(s, run_id, tenant_id, ok=False, error=str(e))
                except Exception as e3:
                    print(f"[run] _mark_finished (on error) for run {run_id}: {e3}")

            raise HTTPException(status_code=502, detail=f"Upstream stream error: {e}")

    headers_out = {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        "Pragma": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
    return StreamingResponse(_gen(), media_type="text/event-stream", headers=headers_out)


def _current_parent_run_id() -> Optional[str]:
    for k in ("WINDMILL_JOB_ID", "WM_JOB_ID", "WINDMILL_RUN_ID", "WM_RUN_ID"):
        v = os.getenv(k)
        if v:
            return v
    return None

def _affinity_for_parent(parent_job_id: Optional[str]) -> str:
    return f"job-{parent_job_id}" if parent_job_id else f"job-{uuid.uuid4().hex[:8]}"

## NEW – résolution d'une clé API (full) vers son enregistrement
async def _lookup_api_key(session: AsyncSession, full_key: Optional[str]) -> Optional[ApiKey]:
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

# === NEW: ENV EXTRACTION (pyproject / requirements) ==========================
def _parse_pyproject_toml(txt: str) -> tuple[Optional[str], list[str]]:
    """
    Retourne (requires_python_spec, deps_list) depuis un pyproject.toml.
    Gère [project] (PEP 621) et fallback Poetry.
    """
    data = {}
    try:
        try:
            import tomllib as _toml  # Python 3.11+
        except Exception:
            import tomli as _toml     # fallback si dispo
        data = _toml.loads(txt)
    except Exception:
        data = {}

    spec: Optional[str] = None
    deps: list[str] = []

    proj = data.get("project") or {}
    if "requires-python" in proj:
        spec = proj.get("requires-python")
    if proj.get("dependencies"):
        deps = list(proj["dependencies"])

    # Fallback Poetry ([tool.poetry.dependencies])
    if not deps:
        tool = data.get("tool") or {}
        poetry = tool.get("poetry") or {}
        pd = poetry.get("dependencies") or {}
        for name, v in pd.items():
            if name.lower() == "python":
                if not spec and isinstance(v, str):
                    spec = v
                continue
            if isinstance(v, str):
                # v peut être ">=3.10" ou "1.2.3"
                if v.startswith((">=", "<=", "==", "~=", ">", "<")):
                    deps.append(f"{name}{v}")
                else:
                    deps.append(f"{name}=={v}")
            elif isinstance(v, dict):
                ver = v.get("version")
                if ver:
                    if ver.startswith((">=", "<=", "==", "~=", ">", "<")):
                        deps.append(f"{name}{ver}")
                    else:
                        deps.append(f"{name}=={ver}")

    return spec, deps


def _extract_env_from_zip_b64(b64: str) -> dict:
    """
    Ouvre le bundle ZIP et extrait:
      - pyproject.toml (texte brut)
      - requires_python (spec ex: '==3.13.7' ou '>=3.10,<3.13')
      - python (version exacte si '==x.y.z' détecté)
      - requirements / reqs (liste + string join newline)
    Fallback si pas de pyproject: requirements.txt.
    """
    raw = base64.b64decode(b64)
    zf = zipfile.ZipFile(io.BytesIO(raw))

    # 1) pyproject.toml
    pypath = next((n for n in zf.namelist() if n.lower().endswith("pyproject.toml")), None)
    if pypath:
        pytext = zf.read(pypath).decode("utf-8", "ignore")
        spec, deps = _parse_pyproject_toml(pytext)
        out: dict = {"pyproject": pytext}
        if spec:
            out["requires_python"] = spec
            m = re.search(r"==\s*([0-9]+(?:\.[0-9]+){1,2})", spec)
            if m:
                out["python"] = m.group(1)  # ex: 3.13.7
                out["pyver"] = out["python"]
        if deps:
            out["requirements"] = deps
            out["reqs"] = "\n".join(deps)
        return out

    # 2) requirements.txt (fallback)
    reqpath = next((n for n in zf.namelist() if n.lower().endswith("requirements.txt")), None)
    if reqpath:
        reqtext = zf.read(reqpath).decode("utf-8", "ignore")
        deps = [ln.strip() for ln in reqtext.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        out = {"requirements_txt": reqtext}
        if deps:
            out["requirements"] = deps
            out["reqs"] = "\n".join(deps)
        return out

    return {}


def _hydrate_env_from_bundle_zip_in_body(b: Dict[str, Any]) -> Dict[str, Any]:
    """
    Si body possède bundle_zip_b64 MAIS pas encore d'info d'env,
    injecte pyproject/requirements/python à partir du ZIP.
    N'écrase JAMAIS des champs déjà fournis par l'appelant.
    """
    if not isinstance(b, dict) or "bundle_zip_b64" not in b:
        return b

    # Ne pas écraser si déjà présent
    if any(k in b for k in ("pyproject", "requirements", "reqs", "requires_python", "python", "pyver")):
        return b

    try:
        env = _extract_env_from_zip_b64(b["bundle_zip_b64"])
        if env:
            nb = dict(b)
            for k, v in env.items():
                nb.setdefault(k, v)
            # Confort: aligne pyver si on a 'python'
            if "python" in nb and "pyver" not in nb:
                nb["pyver"] = nb["python"]
            return nb
    except Exception as e:
        print(f"[debug] env hydrate skipped: {e}")

    return b
# ============================================================================

# ============================ RUNS HELPERS (DB) ===============================
from fastapi import Request

async def _create_run(session: AsyncSession, *, key: ApiKey, body: Dict[str, Any], request: Optional[Request] = None) -> Run:
    deployment_name = (
        (isinstance(body, dict) and (body.get("deployment_name") or body.get("name")))
        or "gateway.submit"
    )

    # 1) Always create a fresh params dict
    params = dict(body) if isinstance(body, dict) else {}

    # 2) Inject executor info BEFORE storing in Run
    executor = _resolve_executor(request, body if isinstance(body, dict) else {})
    params["_executor"] = executor

    run = Run(
        tenant_id=key.tenant_id,
        api_key_id=key.id,
        user_id=key.user_id,
        deployment_name=str(deployment_name),
        parameters=params,  # <-- Use modified params, not raw body
        status="submitted",
        submitted_at=utcnow(),
    )
    # ---- NEW: snapshot des IDs + pricing si fournis -------------------------
    if isinstance(body, dict):
        fn_id = body.get("function_id") or body.get("functionId")
        fv_id = body.get("function_version_id") or body.get("functionVersionId")
        # Ne renseigner que des IDs compatibles (UUID 36) pour respecter la FK + la taille.
        if isinstance(fn_id, str) and fn_id.strip():
            _v = str(fn_id).strip()
            if len(_v) <= 36:
                run.function_id = _v
            else:
                print(f"[debug] _create_run: ignoring function_id too long ({len(_v)} > 36)")
        if isinstance(fv_id, str) and fv_id.strip():
            _v = str(fv_id).strip()
            if len(_v) <= 36:
                run.function_version_id = _v
            else:
                print(f"[debug] _create_run: ignoring function_version_id too long ({len(_v)} > 36)")

        # Si le run vient de l'éditeur (pas de function_id public), on NE TOUCHE PAS à function_id
        # (FK + VARCHAR(36)). On s'assure juste que le PID est bien présent dans parameters.
        ed_pid = body.get("editor_project_id") or body.get("editorProjectId")
        if ed_pid:
            run.editor_project_id = str(ed_pid)
            # on le garde aussi dans parameters pour compat :
            try:
                run.parameters["editor_project_id"] = str(ed_pid)
            except Exception:
                pass

        # snapshot monétisation si function_id connu
        if run.function_id:
            fm = (await session.execute(
                select(FunctionMonetization).where(FunctionMonetization.function_id == run.function_id)
            )).scalars().first()
            if fm:
                try:
                    run.price_per_second_tokens_snapshot = int(Decimal(fm.price_per_second_tokens or 0))
                except Exception:
                    run.price_per_second_tokens_snapshot = int(fm.price_per_second_tokens or 0)
                run.creator_share_pct_snapshot = int(fm.creator_share_pct or 0)
    # -------------------------------------------------------------------------

    session.add(run)
    await session.flush()  # obtient run.id
    await emit_event(session, tenant_id=key.tenant_id, kind="run_submitted", run_id=run.id)
    await session.commit()
    return run

async def _mark_started(session: AsyncSession, run_id: str, tenant_id: str):
    run = await session.get(Run, run_id)
    if not run:
        return

    if run.started_at is None:
        run.status = "started"
        run.started_at = utcnow()
        await emit_event(session, tenant_id=tenant_id, kind="run_started", run_id=run_id)
        # On fige tout de suite le début pour que la durée soit fiable
        await session.flush()
        await session.commit()


from core import ComputeTier
from decimal import Decimal
import math

async def _mark_finished(session: AsyncSession, run_id: str, tenant_id: str, *, ok: bool, error: Optional[str] = None):
    run = await session.get(Run, run_id)
    if not run:
        return

    # 1) Fixer la fin et calculer la durée AVANT tout débit
    now = utcnow()
    if run.finished_at is None:
        run.finished_at = now

    if error:
        run.error = (str(error) or "")[:500]

    run.status = "succeeded" if ok else "failed"

    # Base temporelle robuste: started_at sinon created_at
    base = run.started_at or getattr(run, "submitted_at", None)
    secs = 0
    if base and run.finished_at:
        # total_seconds() + ceil pour éviter 0s par troncature
        secs = int(math.ceil((run.finished_at - base).total_seconds()))
        secs = max(1, secs) if ok else max(0, secs)

    # Ne jamais diminuer billed_seconds si déjà posé
    prev_secs = int(run.billed_seconds or 0)
    run.billed_seconds = max(prev_secs, secs)
    await session.flush()

    # 1.bis) Chercher le ComputeTier associé à ce run (si présent)
    compute_tier: Optional[ComputeTier] = None
    compute_price_per_second = Decimal("0")
    compute_fixed_tokens = Decimal("0")

    try:
        # On suppose que Run a un champ compute_tier_id (NULL si non défini)
        if getattr(run, "compute_tier_id", None):
            compute_tier = await session.get(ComputeTier, run.compute_tier_id)

        if compute_tier is not None:
            compute_price_per_second = Decimal(compute_tier.price_per_second_tokens or 0)
            compute_fixed_tokens = Decimal(compute_tier.price_fixed_tokens or 0)

            # Snapshot optionnel pour debug / UI
            try:
                run.parameters = dict(run.parameters or {})
                run.parameters.update({
                    "_compute_tier_id":                compute_tier.id,
                    "_compute_tier_key":               compute_tier.key,
                    "_compute_price_per_second_tokens": float(compute_price_per_second),
                    "_compute_fixed_tokens":            float(compute_fixed_tokens),
                })
            except Exception:
                pass

            await session.flush()
    except Exception as _e:
        print(f"[billing] failed to load ComputeTier for run {run.id}: {_e}")
        compute_tier = None
        compute_price_per_second = Decimal("0")
        compute_fixed_tokens = Decimal("0")

    # 2) Déterminer si la fonction est monétisée + si l'appelant est owner
    is_monetized = False
    try:
        if run.function_id:
            fm = (await session.execute(
                select(FunctionMonetization).where(FunctionMonetization.function_id == run.function_id)
            )).scalars().first()
            is_monetized = bool(
                fm and (
                    (getattr(fm, "price_per_second_tokens", 0) or 0) > 0 or
                    (getattr(fm, "price_fixed_tokens", 0) or 0) > 0
                )
            )
    except Exception:
        is_monetized = False

    is_owner = False
    try:
        if run.api_key_id and run.function_id:
            ak = await session.get(ApiKey, run.api_key_id)
            created_by = (await session.execute(
                select(Function.created_by).where(Function.id == run.function_id)
            )).scalar_one_or_none()
            is_owner = bool(ak and created_by and ak.user_id == created_by)
    except Exception:
        is_owner = False

    # 3) Compute: si non monétisée (ou owner) → débit immédiat du compute.
    #    Si monétisée (et pas owner) → on calcule le coût compute "à blanc" (dry-run).
    #
    #    Si un ComputeTier est présent → on utilise price_fixed_tokens + price_per_second_tokens
    #    de ce tier pour calculer le coût machine réel. Sinon, on retombe sur l'ancien
    #    comportement (charge_run_tokens_if_needed / tokens_cost_for_seconds).
    compute_tokens = 0
    billed_s = int(run.billed_seconds or 0)

    def _compute_tokens_from_tier() -> int:
        if compute_tier is None or billed_s <= 0:
            return 0

        # On fait le calcul en Decimal, puis on passe en microtokens (×1000),
        # puis ceil pour éviter les fractions.
        per_s = compute_price_per_second if compute_price_per_second is not None else Decimal("0")
        fixed = compute_fixed_tokens if compute_fixed_tokens is not None else Decimal("0")

        total = Decimal("0")
        if fixed > 0:
            total += fixed
        if per_s > 0 and billed_s > 0:
            total += per_s * Decimal(billed_s)

        total_micro = total * MICROTOKENS_FACTOR
        return max(0, int(math.ceil(float(total_micro))))

    if (not is_monetized) or is_owner:
        # CAS 1 : non monétisée ou owner → on débite directement le compute.
        if compute_tier is not None:
            compute_tokens = _compute_tokens_from_tier()
            try:
                run.billed_tokens = int(compute_tokens or 0)
                await session.flush()
            except Exception as _e:
                print(f"[billing] failed to assign billed_tokens from ComputeTier for run {run.id}: {_e}")
        else:
            # Fallback: ancien comportement
            await charge_run_tokens_if_needed(session, run)
            compute_tokens = int(run.billed_tokens or 0)
    else:
        # CAS 2 : monétisée & pas owner → compute en dry-run
        if compute_tier is not None:
            compute_tokens = _compute_tokens_from_tier()
        else:
            # Fallback: ancien comportement
            compute_tokens = tokens_cost_for_seconds(int(run.billed_seconds or 0))

    # 4) (Optionnel) Snapshot "owner discount" pour la télémétrie UI
    try:
        if is_monetized and run.function_id and run.api_key_id and int(run.billed_seconds or 0) > 0:
            ak = await session.get(ApiKey, run.api_key_id)
            fn = (await session.execute(select(Function).where(Function.id == run.function_id))).scalars().first()
            is_owner_now = bool(ak and fn and ak.user_id == fn.created_by)
            if is_owner_now:
                fm = (await session.execute(
                    select(FunctionMonetization).where(FunctionMonetization.function_id == run.function_id)
                )).scalars().first()
                if fm:
                    billed_s = int(run.billed_seconds or 0)
                    per_s_snapshot = run.price_per_second_tokens_snapshot
                    per_s = Decimal(per_s_snapshot if per_s_snapshot is not None else (fm.price_per_second_tokens or 0))
                    fixed = Decimal(fm.price_fixed_tokens or 0)

                    normal_tokens = (math.ceil(float(fixed)) if fixed > 0 else 0) \
                                    + (math.ceil(float(per_s * Decimal(billed_s))) if per_s > 0 else 0)
                    # 1000 microtokens par seconde (1 ancien token/s)
                    owner_tokens = math.ceil(float(Decimal(billed_s) * MICROTOKENS_FACTOR))

                    try:
                        run.parameters.update({
                            "_price_public_tokens":           int(normal_tokens),
                            "_price_public_paid_tokens":      int(owner_tokens),
                            "_owner_discount_tokens":         int(discount_tokens),
                        })
                    except Exception:
                        run.parameters = dict(run.parameters or {})
                        run.parameters.update({
                            "_price_public_tokens":           int(normal_tokens),
                            "_price_public_paid_tokens":      int(owner_tokens),
                            "_owner_discount_tokens":         int(discount_tokens),
                        })
                    await session.flush()
    except Exception as _e:
        print(f"[billing] owner discount snapshot (gateway) failed for run {run.id}: {_e}")

    # 5) Monétisation publique (prix + redistribution) UNIQUEMENT si ok & pas owner
    price_tokens = 0
    creator_tokens = 0
    if ok and run.api_key_id and is_monetized and (not is_owner):
        try:
            price_tokens, creator_tokens = await settle_monetization_for_run(
                session, run, extra_compute_tokens=int(compute_tokens or 0)
            )
        except Exception as _e:
            # Ne fait pas échouer le run si la monétisation plante
            print(f"[billing] monetization settle failed for run {run.id}: {_e}")

    # 6) Refléter le total payé dans billed_tokens pour l’UI/metrics
    #    - monétisée & pas owner: billed_tokens = price_tokens (déjà tout inclus)
    #    - sinon: on ne touche pas (compute déjà posé plus haut le cas échéant)
    if ok and is_monetized and (not is_owner):
        try:
            run.billed_tokens = int(price_tokens or 0)
            await session.flush()
        except Exception:
            pass

    # 7) event + commit
    await emit_event(
        session, tenant_id=tenant_id,
        kind="run_succeeded" if ok else "run_failed",
        run_id=run_id,
        value={
            "billed_seconds": int(run.billed_seconds or 0),
            "billed_tokens": int(run.billed_tokens or 0),
            "price_tokens": int(price_tokens or 0),
            "creator_tokens": int(creator_tokens or 0),
        },
    )
    await session.commit()


# --- NEW: buckets logiques alignés sur s3_api.py (valeurs par défaut identiques)
BUCKET_PUBLIC = os.getenv("BUCKET_PUBLIC", "public")
BUCKET_PRIVATE = os.getenv("BUCKET_PRIVATE", "private")
BUCKET_TMP = os.getenv("BUCKET_TMP", "tmp")

# Taille max (sécurité) pour les ingests par URL/base64 (en Mo)
try:
    MAX_INGEST_SIZE_MB = int(os.getenv("SK_MAX_INGEST_SIZE_MB", "100") or "100")
except Exception:
    MAX_INGEST_SIZE_MB = 100

import mimetypes

def _visibility_to_bucket(v: str) -> str:
    v = (v or "").strip().lower()
    if v == "public":
        return BUCKET_PUBLIC
    if v == "tmp":
        return BUCKET_TMP
    return BUCKET_PRIVATE  # défaut = privé

def _safe_filename(name: Optional[str]) -> str:
    base = (name or "file.bin").strip() or "file.bin"
    base = os.path.basename(base)[:180]
    return base or "file.bin"

def _output_object_key(*, tenant_id: str, owner_id: str, asset_kind: str, filename: str) -> str:
    # même forme que s3_api._build_object_key
    now = datetime.datetime.now(tz=datetime.timezone.utc)
    y = now.strftime("%Y"); m = now.strftime("%m")
    fname = _safe_filename(filename)
    return f"{tenant_id}/{asset_kind}/{y}/{m}/{owner_id}/{uuid.uuid4().hex}/{fname}"

async def _put_bytes_to_s3(*, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> Tuple[str, Optional[str], int]:
    """Upload bytes vers MinIO (boto3) en thread, retourne (bucket, etag, size)."""
    s3 = _s3_client_internal()
    size = len(data)
    loop = asyncio.get_running_loop()
    def _do():
        resp = s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)
        return (resp.get("ETag") or "").strip('"') if isinstance(resp, dict) else None
    etag = await loop.run_in_executor(None, _do)
    return bucket, etag, size

async def _download_url_bytes(url: str, *, max_mb: int = MAX_INGEST_SIZE_MB, timeout: float = 60.0) -> Tuple[bytes, Optional[str]]:
    """Télécharge une URL http(s) en mémoire avec limite; retourne (bytes, content_type)."""
    cap = max_mb * 1024 * 1024
    buf = bytearray()
    ct_hdr = None
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            if r.status_code >= 400:
                raise HTTPException(502, f"Fetch error {r.status_code} for {url}")
            ct_hdr = (r.headers.get("content-type") or "").split(";")[0].strip() or None
            async for chunk in r.aiter_bytes():
                if chunk:
                    buf.extend(chunk)
                    if len(buf) > cap:
                        raise HTTPException(413, f"Remote file too large (> {max_mb} MB): {url}")
    return (bytes(buf), ct_hdr or None)

# ============================ FILE ARTIFACT INGEST ===========================

from urllib.parse import urlparse

def _extract_file_candidates(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Récupère une liste d'objets 'descripteurs de fichiers' depuis un payload JSON,
    en tolérant plusieurs formes usuelles renvoyées par l'executor.
    Clés tolérées: 'uploaded', 'uploads', 'files', 'artifacts', 'output_files'
    (au top-level ou sous 'value' / 'result' / 'outputs' / 'meta').
    """
    if not isinstance(payload, dict):
        return []
    def _pick(d: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
        for k in ("uploaded", "uploads", "files", "artifacts", "output_files"):
            v = d.get(k)
            if isinstance(v, list) and all(isinstance(x, dict) for x in v):
                return v  # type: ignore
        return None

    # 1) top-level direct
    cand = _pick(payload)
    if cand:
        return cand  # type: ignore

    # 2) sous-niveaux fréquents
    for subk in ("value", "result", "outputs", "meta", "data"):
        sub = payload.get(subk)
        if isinstance(sub, dict):
            cand = _pick(sub)
            if cand:
                return cand  # type: ignore

    return []

def _parse_bucket_key_from_desc(d: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """
    Essaie de déduire (s3_bucket, s3_key) à partir du descripteur.
    Clés tolérées: (bucket & object_key|key), (s3_bucket & s3_key), ou url s3://... / http(s)://.../<bucket>/<key>
    """
    bucket = None
    key = None

    # Formes explicites
    if isinstance(d.get("s3_bucket"), str) and isinstance(d.get("s3_key"), str):
        return d["s3_bucket"], d["s3_key"]
    if isinstance(d.get("bucket"), str) and isinstance(d.get("object_key"), str):
        return d["bucket"], d["object_key"]
    if isinstance(d.get("bucket"), str) and isinstance(d.get("key"), str):
        return d["bucket"], d["key"]

    # URL → tenter de parser
    url = d.get("url") or d.get("s3_url") or d.get("download_url")
    if isinstance(url, str):
        if url.startswith("s3://"):
            # s3://bucket/key...
            try:
                u = urlparse(url)
                path = (u.path or "").lstrip("/")
                parts = path.split("/", 1)
                if u.netloc and len(parts) == 2:
                    return u.netloc, path
            except Exception:
                pass
        else:
            # http(s)://host/<bucket>/<key...>
            try:
                u = urlparse(url)
                path = (u.path or "").lstrip("/")
                parts = path.split("/", 1)
                if len(parts) == 2:
                    return parts[0], parts[1]
            except Exception:
                pass

    return bucket, key


async def _ingest_files_from_result(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: Optional[str],
    run_id: Optional[str],
    result: Dict[str, Any],
    default_visibility: str = "private",
    default_asset_kind: str = "function_output",
) -> List[str]:
    """
    Ingest file descriptors returned by an executor into FileAsset rows.

    ✅ Backward-compatible with the previous behavior.
    ➕ Adds support for more descriptor shapes (url/s3_url, file_id, kind/type, mimetype, etc.),
       safer size parsing, and richer tags for traceability — without altering prior semantics.
    """
    user_fallback = user_id or "00000000-0000-0000-0000-000000000000"
    files = _extract_file_candidates(result)
    if not files:
        return []

    created_ids: List[str] = []

    for desc in files:
        if not isinstance(desc, dict):
            # Ignore non-dicts defensively (keeps old behavior: simply skip)
            continue

        # --- 0) Fast-path: a pre-existing FileAsset reference -----------------
        # Accepts either "file_id" or "id" when clearly a FileAsset id.
        file_id = (desc.get("file_id") or desc.get("id") or "").strip()
        if file_id:
            existing_by_id = (await session.execute(
                select(FileAsset).where(FileAsset.id == file_id)
            )).scalars().first()
            if existing_by_id:
                created_ids.append(existing_by_id.id)
                continue  # do not create a duplicate

        # --- 1) Visibility / logical bucket-class --------------------------------
        # DB constraint still: {'public','private','tmp'} — keep logic intact.
        # Also tolerate synonyms and legacy fields; never override if invalid.
        raw_visibility = (
            desc.get("visibility")
            or desc.get("access")
            or desc.get("scope")
            or default_visibility
        )
        visibility = (str(raw_visibility).strip().lower() or default_visibility)
        if visibility not in ("private", "public", "tmp"):
            visibility = default_visibility
        bucket_class = visibility  # unchanged semantics

        # Edge: if someone sent {"bucket": "public"} *without* an S3 key (logical),
        # we allow it as visibility. If "bucket" contains a real S3 bucket, it
        # will be handled below via _parse_bucket_key_from_desc().
        if (
            not desc.get("key")
            and not desc.get("object_key")
            and not desc.get("url")
            and isinstance(desc.get("bucket"), str)
            and desc["bucket"].lower() in ("private", "public", "tmp")
        ):
            bucket_class = desc["bucket"].lower()

        # --- 2) S3 meta (real) ----------------------------------------------------
        # Supports: {"bucket","key"} or {"s3_bucket","s3_key"} or {"url"/"s3_url"} s3://bucket/key
        # and will gracefully ignore non-S3 http(s) presigned links for storage decisions.
        s3_bucket, s3_key = _parse_bucket_key_from_desc(desc)

        # --- 3) Keys / identifiers ------------------------------------------------
        sha256 = (
            desc.get("sha256")
            or desc.get("checksum")
            or desc.get("sha")
            or desc.get("sha-256")
            or desc.get("checksum_sha256")
        )

        # Safer size parsing (keeps old behavior when clean ints)
        size_bytes_val = desc.get("size_bytes", desc.get("size", 0))
        try:
            size_bytes = int(size_bytes_val) if size_bytes_val is not None else 0
        except (TypeError, ValueError):
            try:
                size_bytes = int(float(size_bytes_val))
            except Exception:
                size_bytes = 0

        # 4) Canonicalize object_key: prefer object_key/key, fallback to s3_key
        object_key = (
            desc.get("object_key")
            or desc.get("key")
            or (s3_key or "")
        )
        # Tolerate common alternates (no change to earlier priority order)
        if not object_key:
            # Sometimes we receive "url"/"s3_url" s3://bucket/key
            url_like = desc.get("s3_url") or desc.get("url") or desc.get("path") or desc.get("filepath")
            if isinstance(url_like, str) and url_like.startswith("s3://"):
                try:
                    # naive split; _parse_bucket_key_from_desc already tried, this is just a fallback
                    without_scheme = url_like[5:]
                    parts = without_scheme.split("/", 1)
                    object_key = parts[1] if len(parts) == 2 else ""
                except Exception:
                    object_key = ""

        if object_key.startswith("/"):
            object_key = object_key.lstrip("/")

        if not object_key:
            # If no usable key, dedupe by (sha256, size) like before
            if sha256 and size_bytes > 0:
                existing = (await session.execute(
                    select(FileAsset).where(
                        FileAsset.sha256 == sha256,
                        FileAsset.size_bytes == size_bytes,
                    )
                )).scalars().first()
                if existing:
                    created_ids.append(existing.id)
                    continue
            # Else fabricate a stable key tied to the run (unchanged fallback spirit)
            object_key = f"runs/{run_id or 'unknown-run'}/artifacts/{uuid.uuid4().hex}"

        # 4bis) si l'exécuteur a téléversé en multipart direct, finaliser ici (idempotent côté appelant)
        mpu = desc.get("multipart_upload")
        if mpu and isinstance(mpu, dict) and mpu.get("upload_id") and mpu.get("parts"):
            try:
                raw_parts = mpu.get("parts") or []
                parts: List[Dict[str, object]] = []
                for p in raw_parts:
                    # tolérer {PartNumber, ETag} ou {part_number, etag}
                    pn = p.get("PartNumber") or p.get("part_number")
                    et = p.get("ETag") or p.get("etag")
                    if pn is None or et is None:
                        continue
                    try:
                        pn_i = int(pn)
                    except Exception:
                        continue
                    parts.append({"PartNumber": pn_i, "ETag": et})
                parts.sort(key=lambda x: int(x["PartNumber"]))
                if parts:
                    await complete_multipart_from_manifest(
                        bucket=bucket_class,
                        key=object_key,
                        upload_id=mpu["upload_id"],
                        parts=parts,
                    )
                    # À ce stade, l'objet final est bien en S3 sous (bucket_class/object_key)
                    s3_bucket, s3_key = bucket_class, object_key
            except Exception:
                # ne pas casser l'ingest : si l'upload est déjà complété/invalidé, on continue
                pass

        # --- 5) Fast dedupe via (bucket_class, object_key) ------------------------
        existing = (await session.execute(
            select(FileAsset).where(
                FileAsset.bucket == bucket_class,
                FileAsset.object_key == object_key,
            )
        )).scalars().first()
        if existing:
            created_ids.append(existing.id)
            continue

        # --- 6) Ancillary fields (tolerate synonyms; keep defaults) ---------------
        content_type = (
            desc.get("content_type")
            or desc.get("mime_type")
            or desc.get("mimetype")
            or desc.get("mime")
            or "application/octet-stream"
        )
        etag = desc.get("etag") or desc.get("md5")  # ETag often equals MD5 on simple uploads
        # Prefer explicit filename; otherwise derive from object_key
        filename = (
            desc.get("filename")
            or desc.get("original_filename")
            or desc.get("name")
            or os.path.basename(object_key)  # unchanged fallback
            or "file"
        )
        asset_kind = (desc.get("asset_kind") or desc.get("kind") or desc.get("type") or default_asset_kind).strip() or default_asset_kind

        # --- 7) Attempt insert (race-safe), preserving old behavior ---------------
        try:
            fa = FileAsset(
                tenant_id=tenant_id,
                user_id=user_fallback,
                bucket=bucket_class,
                object_key=object_key,
                asset_kind=asset_kind,
                visibility=bucket_class,
                content_type=content_type,
                size_bytes=size_bytes,
                etag=etag,
                sha256=sha256,
                status="completed",
                metadata_json={
                    "run_id": run_id,
                    "filename": filename,
                },
                # Enrich tags (non-breaking): keep legacy keys and add a few helpful ones
                tags_json={k: v for k, v in {
                    "s3_bucket": s3_bucket,
                    "s3_key": s3_key,
                    "source": desc.get("source") or "executor_return",
                    "provided_visibility": raw_visibility,
                    "provided_url": desc.get("url") or desc.get("s3_url") or desc.get("presigned_url"),
                }.items() if v},
                completed_at=utcnow(),
            )
            session.add(fa)
            await session.flush()
            created_ids.append(fa.id)
        except IntegrityError:
            await session.rollback()
            # Someone else inserted it first; return their ID (unchanged behavior)
            existing = (await session.execute(
                select(FileAsset).where(
                    FileAsset.bucket == bucket_class,
                    FileAsset.object_key == object_key,
                )
            )).scalars().first()
            if existing:
                created_ids.append(existing.id)
            else:
                # Very rare: retry with a modified key (unchanged fallback logic)
                fallback_key = f"{object_key}.dup-{uuid.uuid4().hex[:8]}"
                fa = FileAsset(
                    tenant_id=tenant_id,
                    user_id=user_fallback,
                    bucket=bucket_class,
                    object_key=fallback_key,
                    asset_kind=asset_kind,
                    visibility=bucket_class,
                    content_type=content_type,
                    size_bytes=size_bytes,
                    etag=etag,
                    sha256=sha256,
                    status="completed",
                    metadata_json={
                        "run_id": run_id,
                        "filename": filename,
                        "note": "dedupe-fallback",
                    },
                    tags_json={k: v for k, v in {
                        "s3_bucket": s3_bucket,
                        "s3_key": s3_key,
                        "source": desc.get("source") or "executor_return",
                        "provided_visibility": raw_visibility,
                        "provided_url": desc.get("url") or desc.get("s3_url") or desc.get("presigned_url"),
                    }.items() if v},
                    completed_at=utcnow(),
                )
                session.add(fa)
                await session.flush()
                created_ids.append(fa.id)

    await session.commit()
    return created_ids




# ============================ LOGS RECORDER ===================================

class _RunLogRecorder:
    """
    Spool les chunks SSE dans un fichier temporaire.
    À la fin:
      - si MinIO configuré et lib installée -> upload
      - sinon: garde localement
    Crée un FileAsset (asset_kind='run_log') taggé par run_id.
    """
    def __init__(self, run_id: str, tenant_id: Optional[str] = None, user_id: Optional[str] = None, *, async_writer: bool = True):
        self.tenant_id = tenant_id
        self.user_id = user_id
        self.run_id = run_id
        self.tmp_path = pathlib.Path(tempfile.mkstemp(prefix=f"run-{run_id}-", suffix=".sse")[1])
        self._fh = open(self.tmp_path, "ab", buffering=64 * 1024)
        self._sha256 = hashlib.sha256()
        self._size = 0
        self._last_cp = time.time()
        self._cp_keys: list[str] = []
        self._dropped = 0  # chunks de logs abandonnés (backpressure)

        # writer asynchrone (thread) pour ne pas bloquer l'event loop
        self._async = bool(async_writer)
        self._q: Optional["queue.Queue[Optional[bytes]]"] = None
        self._tw: Optional[threading.Thread] = None
        if self._async:
            self._q = queue.Queue(maxsize=64)
            self._tw = threading.Thread(target=self._writer_loop, name=f"runlog-{run_id}", daemon=True)
            self._tw.start()

    def _writer_loop(self):
        assert self._q is not None
        while True:
            chunk = self._q.get()
            if chunk is None:
                break
            try:
                self._fh.write(chunk)
                self._sha256.update(chunk)
                self._size += len(chunk)
            except Exception:
                # on ne casse pas le flux pour un problème de log
                pass

    def enqueue(self, chunk: bytes):
        """File un chunk vers le thread writer (non bloquant si possible)."""
        if not chunk:
            return
        if self._async and self._q is not None:
            try:
                self._q.put_nowait(chunk); return
            except queue.Full:
                # 🔥 Ne JAMAIS bloquer la boucle: on droppe le chunk si activé
                if STREAM_DROP_ON_BACKPRESSURE:
                    self._dropped += 1
                    return
                # sinon fallback sync (comportement ancien)
        # mode sync (ou fallback explicite)
        try:
            self._fh.write(chunk)
            self._sha256.update(chunk)
            self._size += len(chunk)
        except Exception:
            # on ignore les erreurs d'écriture de logs
            pass

    def write(self, chunk: bytes):
        # rétro-compat (utilisé si on ne veut pas changer l'appelant)
        self.enqueue(chunk)

    def _minio_client(self) -> Optional["Minio"]:
        if LOGS_BACKEND != "minio":
            return None
        if not (MINIO_ENDPOINT and MINIO_ACCESS_KEY and MINIO_SECRET_KEY and Minio):
            return None
        host, secure = _minio_endpoint_and_secure()
        return Minio(host, access_key=MINIO_ACCESS_KEY, secret_key=MINIO_SECRET_KEY, secure=secure)

    def object_name(self) -> str:
        """
        Clé S3 finale des logs:
          <tenant>/runs/<user_id>/<run_id>/logs.sse
        Fallback si tenant inconnu:
          runs/<run_id>/logs.sse (ancien comportement via RUN_LOGS_PREFIX)
        """
        if self.tenant_id:
            uid = self.user_id or "anonymous"
            return f"{self.tenant_id}/runs/{uid}/{self.run_id}/logs.sse"
        return f"{RUN_LOGS_PREFIX}/{self.run_id}/logs.sse"

    def _checkpoint_object_name(self) -> str:
        ts = int(time.time())
        if self.tenant_id:
            uid = self.user_id or "anonymous"
            return f"{self.tenant_id}/runs/{uid}/{self.run_id}/checkpoints/{ts}.sse"
        return f"{RUN_LOGS_PREFIX}/{self.run_id}/checkpoints/{ts}.sse"

    def maybe_checkpoint(self):
        """
        Si RUN_LOGS_FLUSH_INTERVAL_SECONDS > 0 et MinIO configuré,
        uploade un snapshot complet actuel dans /checkpoints/ (aucune écriture DB).
        """
        if RUN_LOGS_FLUSH_INTERVAL_SECONDS <= 0:
            return
        client = self._minio_client()
        if not client:
            return
        now = time.time()
        if (now - self._last_cp) < RUN_LOGS_FLUSH_INTERVAL_SECONDS:
            return
        try:
            # S'assure que le bucket existe (noop si déjà présent)
            found = client.bucket_exists(MINIO_BUCKET)
            if not found:
                client.make_bucket(MINIO_BUCKET)
            ck = self._checkpoint_object_name()
            with open(self.tmp_path, "rb") as data:
                client.put_object(
                    MINIO_BUCKET, ck, data,
                    length=self._size,
                    content_type="text/event-stream"
                )
            self._cp_keys.append(ck)
            self._last_cp = now
        except Exception as e:
            # On n’échoue pas le run pour un checkpoint raté
            print(f"[logs] checkpoint upload failed for run {self.run_id}: {e}")

    async def finalize(self, tenant_id: str, user_id: Optional[str]) -> Dict[str, Any]:
        # Stoppe le writer thread si présent
        try:
            if self._async and self._q is not None:
                self._q.put(None)
            if self._async and self._tw is not None:
                self._tw.join(timeout=2.0)
        except Exception:
            pass
        # Flush/close
        try:
            self._fh.flush()
        finally:
            self._fh.close()

        s3_bucket = None
        s3_key = None
        content_type = "text/event-stream"
        etag = None

        client = self._minio_client()
        if client:
            try:
                # S'assure que le bucket existe (noop si déjà là)
                found = await asyncio.to_thread(client.bucket_exists, MINIO_BUCKET)
                if not found:
                    await asyncio.to_thread(client.make_bucket, MINIO_BUCKET)
                s3_bucket = MINIO_BUCKET
                s3_key = self.object_name()
                # Upload (sync API) – on lit depuis le fichier
                with open(self.tmp_path, "rb") as data:
                    res = await asyncio.to_thread(
                        client.put_object,
                        MINIO_BUCKET, s3_key, data,
                        self._size,
                        content_type
                    )
                try:
                    etag = getattr(res, "etag", None) or etag
                except Exception:
                    pass
            except Exception as e:
                # Si l'upload échoue, on laisse en local comme fallback
                print(f"[logs] MinIO upload failed for run {self.run_id}: {e}")

        # Enregistre un FileAsset rattaché au run via metadata_json
        async with SessionLocal() as s:
            fa = FileAsset(
                tenant_id=tenant_id,
                user_id=user_id or "00000000-0000-0000-0000-000000000000",
                bucket="private",  # logique applicative (public|private|tmp)
                object_key=self.object_name(),
                asset_kind="run_log",
                visibility="private",
                content_type=content_type,
                size_bytes=self._size,
                etag=etag,
                sha256=self._sha256.hexdigest(),
                status="completed",
                metadata_json={"run_id": self.run_id},
                tags_json={"s3_bucket": s3_bucket, "s3_key": s3_key} if s3_bucket and s3_key else {},
                completed_at=utcnow(),
            )
            s.add(fa)
            await s.flush()

            # 🆕 Snapshot d'un pointeur stable vers ce log dans le Run lui-même
            try:
                run = await s.get(Run, self.run_id)
                if run is not None:
                    try:
                        params = dict(run.parameters or {})
                    except Exception:
                        params = {}

                    params.setdefault("_run_log", {})
                    params["_run_log"].update({
                        "file_asset_id": getattr(fa, "id", None),
                        "bucket": fa.bucket,
                        "object_key": fa.object_key,
                        "s3_bucket": s3_bucket,
                        "s3_key": s3_key,
                        "size": self._size,
                        "sha256": self._sha256.hexdigest(),
                    })
                    run.parameters = params
                    await s.flush()
            except Exception as e:
                # Ne jamais casser un run pour un souci purement observabilité
                print(f"[logs] unable to snapshot _run_log for run {self.run_id}: {e}")

            await s.commit()
            print(
                f"[logs] saved run logs: run_id={self.run_id} fa_id={fa.id} "
                f"backend={{'minio' if s3_bucket else 'local'}} "
                f"path={{'s3://'+s3_bucket+'/'+s3_key if s3_bucket and s3_key else str(self.tmp_path)}} "
                f"size={self._size}B dropped={self._dropped}"
            )
            
        # On peut supprimer le tmp local si upload OK
        try:
            if s3_bucket and s3_key and self.tmp_path.exists():
                self.tmp_path.unlink(missing_ok=True)
        except Exception:
            pass

        # Optionnel : supprimer les checkpoints si non conservés
        client2 = self._minio_client()
        if client2 and self._cp_keys and not RUN_LOGS_KEEP_CHECKPOINTS:
            for ck in list(self._cp_keys):
                try:
                    await asyncio.to_thread(client2.remove_object, MINIO_BUCKET, ck)
                except Exception as e:
                    print(f"[logs] checkpoint remove failed for run {self.run_id}, {ck}: {e}")

        return {
            "size": self._size,
            "sha256": self._sha256.hexdigest(),
            "s3_bucket": s3_bucket,
            "s3_key": s3_key,
            "dropped_chunks": self._dropped,
        }

# ============================ PYSHIM INJECTION ===============================
 
# Always add this at the top of main Python file(s) when absent
SHIM_FILEPATH = (
    "import sys\n"
    "import os\n"
    "from pathlib import Path\n\n"
    "class FilePath(os.PathLike):\n"
    "    def __init__(self, value):\n"
    "        if isinstance(value, FilePath):\n"
    "            self._path = value._path\n"
    "        elif isinstance(value, Path):\n"
    "            self._path = value\n"
    "        else:\n"
    "            self._path = Path(value)\n"
    "    def __fspath__(self):\n"
    "        return str(self._path)\n"
    "    def __str__(self):\n"
    "        return str(self._path)\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._path, name)\n"
    "    sys.stdout.reconfigure(line_buffering=True)"
)

def _looks_python_filename(name: Optional[str]) -> bool:
    if not name:
        return False
    low = name.lower()
    return low.endswith(".py") or low.endswith("/main") or low.endswith("\\main")

def _is_mainish(name: Optional[str]) -> bool:
    if not name:
        return False
    low = name.replace("\\", "/").lower()
    return low.endswith("main.py") or low.endswith("/main.py") or low == "main.py"
def _inject_shim_into_source(src: str) -> str:
    # Avoid double-injection if already present
    head = src[:400]
    if "class FilePath(" in head:
        return src
    return f"{SHIM_FILEPATH}\n\n{src}"

def _inject_shim_single_file(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handle common single-file shapes:
    { filename, content } or { filename, code }
    { main: { filename, content } }  (be forgiving)
    """
    candidate_keys = [
        ("filename", "content"),
        ("filename", "code"),
    ]

    # direct shape
    for k_name, k_src in candidate_keys:
        name = body.get(k_name)
        src = body.get(k_src)
        if isinstance(src, str) and _looks_python_filename(str(name)):
            body[k_src] = _inject_shim_into_source(src)
            return body

    # nested "main"
    if isinstance(body.get("main"), dict):
        main = body["main"]
        for k_name, k_src in candidate_keys:
            name = main.get(k_name)
            src = main.get(k_src)
            if isinstance(src, str) and _looks_python_filename(str(name)):
                main[k_src] = _inject_shim_into_source(src)
                body["main"] = main
                return body

    return body

def _pick_bundle_targets(files: List[Dict[str, Any]], entry_hint: Optional[str]) -> List[int]:
    """
    Return indices of files to patch. Prefer explicit entrypoint, else main.py,
    else the first .py file.
    """
    if not files:
        return []

    # Normalize hint
    hint = (entry_hint or "").strip()
    hint_norm = hint.replace("\\", "/").lower() if hint else ""

    def name_of(f: Dict[str, Any]) -> str:
        return str(f.get("path") or f.get("filename") or "")

    # 1) explicit entrypoint match
    if hint_norm:
        for i, f in enumerate(files):
            nm = name_of(f).replace("\\", "/").lower()
            if nm == hint_norm or nm.endswith("/" + hint_norm):
                return [i]

    # 2) main.py
    mains = [i for i, f in enumerate(files) if _is_mainish(name_of(f))]
    if mains:
        return [mains[0]]

    # 3) first python file
    pys = [i for i, f in enumerate(files) if _looks_python_filename(name_of(f))]
    if pys:
        return [pys[0]]

    return []

def _inject_shim_bundle(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handle bundle shapes like:
    { files: [{ path/filename, content/code }, ...], entrypoint? }
    { bundle: [...] }  (be forgiving)
    """
    files = None
    if isinstance(body.get("files"), list):
        files = body["files"]
    elif isinstance(body.get("bundle"), list):
        files = body["bundle"]

    if not isinstance(files, list):
        return body

    entry_hint = (
        body.get("entrypoint")
        or body.get("main_path")
        or body.get("main")
        or ""
    )

    targets = _pick_bundle_targets(files, entry_hint)
    if not targets:
        return body

    for idx in targets:
        f = files[idx]
        # try content/code keys
        if isinstance(f.get("content"), str):
            f["content"] = _inject_shim_into_source(f["content"])
        elif isinstance(f.get("code"), str):
            f["code"] = _inject_shim_into_source(f["code"])
        files[idx] = f

    # write back
    if "files" in body:
        body["files"] = files
    if "bundle" in body:
        body["bundle"] = files
    return body

def _maybe_inject_pyshim(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Best-effort injection for both single-file and bundle payloads.
    Safe no-op if shapes don't match.
    """
    if not isinstance(body, dict):
        return body

    # If it looks like a bundle, handle bundle first
    if isinstance(body.get("files"), list) or isinstance(body.get("bundle"), list):
        return _inject_shim_bundle(body)

    # Else try single-file
    return _inject_shim_single_file(body)

def _maybe_inject_pyshim_zip(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Si body contient un bundle zippé (bundle_zip_b64), on patch l'entrypoint .py
    en y préfixant le SHIM_FILEPATH (sauf s'il est déjà présent), puis on réencode.
    """
    if not isinstance(body, dict) or "bundle_zip_b64" not in body:
        return body
    import base64, io, zipfile

    raw = base64.b64decode(body["bundle_zip_b64"])
    src_buf = io.BytesIO(raw)
    with zipfile.ZipFile(src_buf, "r") as zr:
        names = zr.namelist()
        # Choix de l'entrypoint: hint → main.py → premier .py
        hint = (body.get("entrypoint") or "main.py").lstrip("./")
        target = hint if hint in names else None
        if not target:
            mains = [n for n in names if n.lower().endswith("main.py")]
            target = mains[0] if mains else None
        if not target:
            pys = [n for n in names if n.lower().endswith(".py")]
            target = pys[0] if pys else None

        # Si pas de .py on ne touche rien
        if not target:
            return body

        dst_buf = io.BytesIO()
        with zipfile.ZipFile(dst_buf, "w", compression=zipfile.ZIP_DEFLATED) as zw:
            for name in names:
                data = zr.read(name)
                if name == target:
                    try:
                        src_text = data.decode("utf-8", "ignore")
                    except Exception:
                        src_text = ""
                    patched = _inject_shim_into_source(src_text).encode("utf-8")
                    zw.writestr(name, patched)
                else:
                    zw.writestr(name, data)

    dst_buf.seek(0)
    body["bundle_zip_b64"] = base64.b64encode(dst_buf.read()).decode("ascii")
    body["entrypoint"] = target
    return body

def _maybe_inject_pyshim_code(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Si le payload est du single-file inline (champ 'code'), préfixe la source
    avec la classe FilePath (comme pour le ZIP) — sauf si déjà présente.
    """
    if not isinstance(body, dict):
        return body
    src = body.get("code")
    if not isinstance(src, str) or not src.strip():
        return body
    head = src[:400]
    if "class FilePath(" in head:
        return body
    body["code"] = _inject_shim_into_source(src)
    return body


# ============================ HEALTH & INFO ==================================

@router.get("/local/health", dependencies=[Depends(_enforce_trusted_clients)])
async def local_health():
    try:
        pong = await _forward_json("GET", _base_path("/gateway/health"), api_key="", body=None)
    except Exception:
        pong = {"ok": False}
    return {"ok": True, "mode": SERVER_MODE, "server_base": SERVER_BASE, "upstream": pong}

@router.get("/local/gateway/health", dependencies=[Depends(_enforce_trusted_clients)])
async def gateway_health(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    api_key = _extract_api_key(x_api_key, authorization) or ""
    return await _forward_json("GET", _base_path("/gateway/health"), api_key=api_key)

# ============================ DEBUG DUMP =====================================

import json, base64, io, zipfile
import re as _re

def _shorten_text(txt: str, limit: int = 1000) -> str:
    try:
        s = str(txt)
    except Exception:
        s = ""
    if len(s) <= limit:
        return s
    return s[:limit] + f"\n… [truncated, +{len(s)-limit} chars]"

def _summarize_files_array(files: list[dict], entry_hint: str | None) -> tuple[str, str]:
    """
    Résume un payload files=[{path|filename, content|code}, ...]
    Retourne (summary_lines, entry_src_head) ; entry_src_head peut être "" si introuvable.
    """
    names = []
    entry_src = ""
    entry = (entry_hint or "main.py").replace("\\", "/").lstrip("./").lower()

    def _name(f: dict) -> str:
        return str(f.get("path") or f.get("filename") or "")

    # lister
    for f in files:
        n = _name(f)
        if not n:
            continue
        sz = len(f.get("content") or f.get("code") or b"")
        names.append(f"{n} ({sz}B)")
    names_preview = ", ".join(names[:8]) + (", …" if len(names) > 8 else "")

    # chercher l’entrypoint
    pick = None
    for f in files:
        nm = _name(f).replace("\\", "/").lower()
        if nm == entry or nm.endswith("/" + entry):
            pick = f
            break
    if pick is None:
        # fallback: main.py puis premier .py
        mains = [f for f in files if _name(f).lower().endswith("main.py")]
        pick = mains[0] if mains else None
    if pick is None:
        pys = [f for f in files if _name(f).lower().endswith(".py")]
        pick = pys[0] if pys else None

    if pick is not None:
        src = pick.get("content")
        if not isinstance(src, str):
            src = pick.get("code") if isinstance(pick.get("code"), str) else ""
        entry_src = _shorten_text(src or "", 1200)

    lines = [
        f"files.count={len(files)}",
        f"files.list={names_preview or '(none)'}",
    ]
    return ("\n".join(lines), entry_src)

def _summary_from_zip(b64: str, entry_hint: str | None) -> tuple[str, str]:
    """
    Résume un bundle_zip_b64: noms de fichiers, entrypoint choisi, tête du code entry.
    """
    entry = (entry_hint or "main.py").lstrip("./")
    try:
        raw = base64.b64decode(b64)
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except Exception as e:
        return (f"zip: invalid ({e})", "")

    names = zf.namelist()
    names_preview = ", ".join(names[:10]) + (", …" if len(names) > 10 else "")
    if entry not in names:
        mains = [n for n in names if n.lower().endswith("main.py")]
        entry = mains[0] if mains else None
    if not entry:
        pys = [n for n in names if n.lower().endswith(".py")]
        entry = pys[0] if pys else None

    head = ""
    if entry:
        try:
            src = zf.read(entry).decode("utf-8", "ignore")
            head = _shorten_text(src, 1200)
        except Exception:
            head = ""
    return (f"zip.count={len(names)}\nzip.list={names_preview}\nzip.entry={entry or '(none)'}", head)

def _debug_print_submit_payload(body: dict[str, Any], *, tag: str = "/gateway/submit") -> dict[str, Any]:
    """
    Log lisible et court de ce qui va partir en exécution. Retourne le body (potentiellement modifié)
    pour pouvoir être chaîné avec les fonctions d'injection.
    """
    try:
        entry = (body.get("entrypoint") or body.get("main_path") or body.get("main") or "main.py")
        pyver = body.get("pyver") or body.get("python") or ""
        reqs  = body.get("reqs") or body.get("requirements") or ""
        only_main     = body.get("only_main")
        publish_mode  = body.get("publish_mode")
        force_publish = body.get("force_publish")
        main_args     = body.get("main_args")
        main_kwargs   = body.get("main_kwargs")

        print(f"[debug] {tag} env: pyver={pyver} reqs=\"{reqs}\" publish_mode={publish_mode} force_publish={force_publish} only_main={only_main}")
        print(f"[debug] {tag} call: entrypoint={entry} main_args={main_args or []} main_kwargs={main_kwargs or {}}")

        if isinstance(body.get("files"), list):
            sumtxt, head = _summarize_files_array(body["files"], entry)
            print(f"[debug] {tag} bundle:\n{sumtxt}")
            if head:
                print(f"[debug] {tag} entry.head:\n{head}")
        elif isinstance(body.get("code"), str):
            head = _shorten_text(body["code"], 1200)
            print(f"[debug] {tag} inline.code entry={entry}\n{head}")
        elif isinstance(body.get("bundle_zip_b64"), str):
            sumtxt, head = _summary_from_zip(body["bundle_zip_b64"], entry)
            print(f"[debug] {tag} bundle.zip:\n{sumtxt}")
            if head:
                print(f"[debug] {tag} zip.entry.head:\n{head}")
        else:
            # dernier recours: dump JSON tronqué
            mini = _shorten_text(json.dumps(body, ensure_ascii=False) if isinstance(body, dict) else str(body), 4000)
            print(f"[debug] {tag} raw:\n{mini}")
    except Exception as e:
        print(f"[debug] {tag} (dump failed): {e}")

    return body

# ============================ LEGACY FUNC RUN ================================

def _dest_path_for_name(namespace: str, name: str) -> str:
    return _base_path(f"/gateway/func/{namespace}/{name}/run")

def _dest_path_for_id(function_id: str) -> str:
    return _base_path(f"/gateway/func/run_id/{function_id}")

@router.post("/local/func/{namespace}/{name}/run", dependencies=[Depends(_enforce_trusted_clients)])
async def run_by_name(
    namespace: str,
    name: str,
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    request: Request = None,  # même pattern que s3_api.py
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    # Forward X-SK-* (si body.output présent, il sera pris en compte côté executor)
    resp = await _http_request(
        "POST", f"{SERVER_BASE}{_dest_path_for_name(namespace, name)}",
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **_xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    ct = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= resp.status_code < 300:
        if ct == "application/json":
            return await _filter_json_async(resp.json())
        return {"ok": True, "value": await _filter_text_async(resp.text)}
    try:
        detail = resp.json()
    except Exception:
        detail = resp.text
    if isinstance(detail, dict):
        detail = await _filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await _filter_text_async(detail)
    raise HTTPException(status_code=resp.status_code, detail=detail)

@router.post("/local/func/run_id/{function_id}", dependencies=[Depends(_enforce_trusted_clients)])
async def run_by_id(
    function_id: str,
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    resp = await _http_request(
        "POST", f"{SERVER_BASE}{_dest_path_for_id(function_id)}",
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **_xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    ct = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= resp.status_code < 300:
        if ct == "application/json":
            return await _filter_json_async(resp.json())
        return {"ok": True, "value": await _filter_text_async(resp.text)}
    try:
        detail = resp.json()
    except Exception:
        detail = resp.text
    if isinstance(detail, dict):
        detail = await _filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await _filter_text_async(detail)
    raise HTTPException(status_code=resp.status_code, detail=detail)

# ============================ GATEWAY PROXY ==================================

@router.post("/gateway/submit", dependencies=[Depends(_enforce_trusted_clients)])
async def local_submit(
    body: Dict[str, Any] = Body(default_factory=dict),
    stream: bool = Query(default=False),
    editor_pid_qs: Optional[str] = Query(default=None, alias="editor_pid"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    """
    Accepte plusieurs formats d'entrée:
      - bundle_zip_b64: base64 d'un ZIP (format final attendu)
      - files[]: [{path|name|filename, content|content_b64|code}, ...]
      - bundle[]: alias de files[]
      - code: string inline; sera écrit à entrypoint (par défaut main.py)
      - pyproject: string (sera ajouté comme pyproject.toml si absent)
      - 🆕 function_id / function_version_id : charge le bundle publié depuis S3 et l’exécute

    Si bundle_zip_b64 est manquant, on fabrique un ZIP à partir des formats permissifs.
    Erreurs 4xx explicites si le contenu est invalide.
    """


    print(f"[PAYLOADO] /gateway/submit stream={stream} keys={(list(body.keys()) if isinstance(body, dict) else [])} has_zip={bool(isinstance(body, dict) and 'bundle_zip_b64' in body)} zip_len={len((body.get('bundle_zip_b64') if isinstance(body, dict) else '') or '')} files_count={len(((body.get('files') if isinstance(body, dict) else None) or (body.get('bundle') if isinstance(body, dict) else None) or []))} has_code={bool(isinstance(body, dict) and isinstance(body.get('code'), str))} code_len={len((body.get('code') if isinstance(body, dict) else '') or '')} entrypoint={(body.get('entrypoint') if isinstance(body, dict) else None)!r} fn_id={(body.get('function_id') if isinstance(body, dict) else None)!r} fv_id={(body.get('function_version_id') if isinstance(body, dict) else None)!r} pyver={((body.get('pyver') if isinstance(body, dict) else None) or (body.get('python') if isinstance(body, dict) else None))!r} reqs_len={len((body.get('reqs') if isinstance(body, dict) else '') or '')} only_main={(body.get('only_main') if isinstance(body, dict) else None)!r} publish_mode={(body.get('publish_mode') if isinstance(body, dict) else None)!r} force_publish={(body.get('force_publish') if isinstance(body, dict) else None)!r} args_len={len(((body.get('main_args') if isinstance(body, dict) else []) or []))} kwargs_keys={list(((body.get('main_kwargs') if isinstance(body, dict) else {}) or {}).keys())} editor_pid_hint={( (isinstance(body, dict) and (body.get('editor_project_id') or body.get('editorProjectId'))) or None )!r} editor_pid_qs={editor_pid_qs!r} size={len(str(body))}")
    import io, base64, zipfile

    def _http_400(msg: str) -> HTTPException:
        return HTTPException(status_code=400, detail=msg)

   

    def _b64_check_and_peek_zip(b64: str) -> zipfile.ZipFile:
        try:
            raw = base64.b64decode(b64, validate=True)
        except Exception:
            raise _http_400("Invalid 'bundle_zip_b64': not valid base64.")
        try:
            bio = io.BytesIO(raw)
            zf = zipfile.ZipFile(bio, "r")
            zf.testzip()  # cohérence ZIP
            return zf
        except Exception:
            raise _http_400("Invalid 'bundle_zip_b64': payload is not a readable ZIP archive.")

    def _files_iter_from_body(b: Dict[str, Any]):
        files_list = []
        if isinstance(b.get("files"), list):
            files_list = b["files"]
        elif isinstance(b.get("bundle"), list):
            files_list = b["bundle"]

        for idx, f in enumerate(files_list):
            if not isinstance(f, dict):
                raise _http_400(f"Invalid files[{idx}]: expected an object.")
            path = f.get("path") or f.get("name") or f.get("filename")
            if not path or not isinstance(path, str):
                raise _http_400(f"Invalid files[{idx}]: missing 'path' (or 'name'/'filename').")
            if "content_b64" in f and isinstance(f["content_b64"], str):
                try:
                    data = base64.b64decode(f["content_b64"], validate=True)
                except Exception:
                    raise _http_400(f"Invalid files[{idx}].content_b64: not valid base64.")
            elif "content" in f and isinstance(f["content"], str):
                data = f["content"].encode("utf-8")
            elif "code" in f and isinstance(f["code"], str):
                data = f["code"].encode("utf-8")
            else:
                raise _http_400(f"Invalid files[{idx}]: provide 'content' (str) or 'content_b64' (b64) or 'code' (str).")
            yield (path, data)

    async def _maybe_resolve_function_bundle(b: Dict[str, Any]) -> Dict[str, Any]:
        """
        🆕 Si function_id ou function_version_id est fourni dans le body,
        on charge le bundle S3 de la version ciblée, puis on retourne un body
        normalisé contenant bundle_zip_b64 + entrypoint. On conserve les args.
        """
        if not isinstance(b, dict):
            return b
        fn_id = b.get("function_id")
        fv_id = b.get("function_version_id")
        if not fn_id and not fv_id:
            return b  # pas de mode ID-only

        bundle_b64, entry = await _load_bundle_from_function_ref(
            session,
            function_id=str(fn_id) if fn_id else None,
            function_version_id=str(fv_id) if fv_id else None,
        )

        nb = dict(b)
        nb["bundle_zip_b64"] = bundle_b64
        nb["entrypoint"] = nb.get("entrypoint") or entry or "main.py"
        # Nettoyage pour éviter les doubles voies côté backend
        for k in ("files", "bundle", "code", "pyproject"):
            nb.pop(k, None)
        return nb

    def _coerce_to_bundle_zip_b64(b: Dict[str, Any]) -> Dict[str, Any]:
        """Retourne un nouveau body avec 'bundle_zip_b64' + 'entrypoint' décidé."""
        if not isinstance(b, dict):
            raise _http_400("Request body must be a JSON object.")

        # 1) Déjà un ZIP → valider + compléter entrypoint si nécessaire
        if isinstance(b.get("bundle_zip_b64"), str):
            zf = _b64_check_and_peek_zip(b["bundle_zip_b64"])
            entry = b.get("entrypoint")
            if not entry or not isinstance(entry, str) or not entry.strip():
                names = zf.namelist()
                entry = "main.py" if "main.py" in names else next((n for n in names if n.lower().endswith(".py")), None)
                if not entry:
                    raise _http_400("Missing 'entrypoint' and no *.py file found in bundle_zip_b64.")
            nb = dict(b)
            nb["entrypoint"] = entry
            return nb

        # 2) Construire depuis files[]/bundle[]/code/pyproject
        items: list[tuple[str, bytes]] = []
        for path, data in _files_iter_from_body(b):
            items.append((path, data))

        code_txt = b.get("code")
        entry_hint = b.get("entrypoint")
        if isinstance(code_txt, str):
            ep = entry_hint if (isinstance(entry_hint, str) and entry_hint.strip()) else "main.py"
            items.append((ep, code_txt.encode("utf-8")))

        if isinstance(b.get("pyproject"), str) and b["pyproject"].strip():
            already = any(p.lower().endswith("pyproject.toml") for p, _ in items)
            if not already:
                items.append(("pyproject.toml", b["pyproject"].encode("utf-8")))

        if not items:
            raise _http_400("No executable content provided. Supply 'bundle_zip_b64' or 'files[]' or 'code'.")

        entry = b.get("entrypoint")
        if not entry or not isinstance(entry, str) or not entry.strip():
            paths = [p for p, _ in items]
            if "main.py" in paths:
                entry = "main.py"
            else:
                first_py = next((p for p in paths if p.lower().endswith(".py")), None)
                if first_py:
                    entry = first_py
                else:
                    has_inline_code = isinstance(code_txt, str)
                    if not has_inline_code:
                        raise _http_400("No Python entrypoint found. Add a *.py file or set 'entrypoint'.")
                    entry = "main.py"

        bio = io.BytesIO()
        try:
            with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for path, data in items:
                    zf.writestr(path, data)
        except Exception as e:
            raise _http_400(f"Failed to build ZIP from provided files: {e}")

        bundle_b64 = base64.b64encode(bio.getvalue()).decode("ascii")
        nb = dict(b)
        nb["bundle_zip_b64"] = bundle_b64
        nb["entrypoint"] = entry
        for k in ("files", "bundle", "code"):
            nb.pop(k, None)
        return nb

    # === -1) Marqueurs “éditeur” (neutre si absent) ==========================
    # Beaucoup de parcours front n’envoient PAS explicitement editor_project_id (ex: Publish).
    # On le récupère donc depuis plusieurs sources et on le ré-injecte dans le body
    # pour que _create_run() puisse le persister.
    try:
        if isinstance(body, dict):
            pm = (body.get("publish_meta") or body.get("publishMeta") or {}) if isinstance(body.get("publish_meta") or body.get("publishMeta"), (dict,)) else {}
            editor_pid = (
                body.get("editor_project_id")
                or body.get("editorProjectId")
                or editor_pid_qs
                or (pm.get("repoId") if isinstance(pm, dict) else None)
                or (pm.get("project_id") if isinstance(pm, dict) else None)
                or (pm.get("projectId") if isinstance(pm, dict) else None)
            )
            if not editor_pid and request is not None:
                hdr_pid = request.headers.get("X-Editor-Project-Id")
                if hdr_pid:
                    editor_pid = hdr_pid
            if not editor_pid and request is not None:
                editor_pid = request.query_params.get("editor_pid") or editor_pid
            if editor_pid and not body.get("editor_project_id"):
                body["editor_project_id"] = str(editor_pid)
                body.setdefault("editor_source", "editor")
                print(f"[debug] /gateway/submit editor marker injected → editor_project_id={body['editor_project_id']!r}")
    except Exception as e:
        print(f"[debug] /gateway/submit editor marker detection failed: {e}")

    # === 0) Auth obligatoire ==================================================
    # NEW – résolution de l'auth: clé fournie OU fallback demo IP
    provided_key = _extract_api_key(x_api_key, authorization)
    key_auth: Optional[ApiKey] = None
    upstream_api_key: Optional[str] = provided_key
    is_demo = False

    if provided_key:
        key_auth = await _lookup_api_key(session, provided_key)
        if not key_auth:
            raise HTTPException(401, "Invalid or inactive API key")
    else:
        # Pas de clé → mode démo IP ?
        if not (DEMO_ENABLED and DEMO_UPSTREAM_API_KEY):
            raise HTTPException(401, "Missing API key")
        # Consommer un “run” depuis le pool IP/UA
        ip = request.client.host if (request and request.client) else "0.0.0.0"
        ua = (request.headers.get("user-agent") or "")
        ip_h, ua_h = hash_ip(ip), hash_ua(ua)
        now = utcnow()
        per_run = SETTINGS.demo_tokens_per_run

        dt: Optional[DemoToken] = (await session.execute(
            select(DemoToken)
            .where(
                DemoToken.ip_hash == ip_h,
                DemoToken.revoked == False,    # noqa: E712
                DemoToken.expires_at > now
            )
            .order_by(DemoToken.created_at.desc())
        )).scalars().first()

        if (not dt) or int(dt.tokens_left or 0) < int(per_run):
            # Allouer un nouveau lot si plafond IP non atteint
            aa = await session.get(AnonIpAllowance, ip_h)
            if not aa:
                aa = AnonIpAllowance(ip_hash=ip_h, granted_tokens_total=0, claims_count=0, first_claim_at=now)
                session.add(aa); await session.flush()
            cap = int(SETTINGS.demo_ip_total_cap_tokens or 0)
            if int(aa.granted_tokens_total or 0) >= cap:
                raise HTTPException(402, "Quota demo IP atteint. Connectez-vous pour continuer.")
            grant = min(int(SETTINGS.demo_claim_grant_tokens or 0), cap - int(aa.granted_tokens_total or 0))
            dt = DemoToken(
                ip_hash=ip_h, ua_hash=ua_h, tokens_granted=grant, tokens_left=max(0, grant - per_run),
                created_at=now, expires_at=now + timedelta(days=int(SETTINGS.demo_token_ttl_days or 0)), revoked=False
            )
            aa.granted_tokens_total = int(aa.granted_tokens_total or 0) + grant
            aa.claims_count = int(aa.claims_count or 0) + 1
            aa.last_claim_at = now
            session.add(dt)
        else:
            dt.tokens_left = int(dt.tokens_left or 0) - int(per_run)
        dt.last_used_at = now
        await session.commit()  # verrouille la conso avant l'appel upstream

        upstream_api_key = DEMO_UPSTREAM_API_KEY
        key_auth = await _lookup_api_key(session, upstream_api_key)
        if not key_auth:
            raise HTTPException(500, "DEMO_UPSTREAM_API_KEY invalide (introuvable/expirée).")
        is_demo = True

    # Flag: appel via ID (function_id / function_version_id) → on stocke en tmp

    # ⬅️ NEW — tenter de récupérer l’ID projet éditeur (body, header, referer)
    try:
        if isinstance(body, dict):
            pm_src = body.get("publish_meta") or body.get("publishMeta")
            pm = pm_src if isinstance(pm_src, dict) else {}
            editor_pid = (
                body.get("editor_project_id")
                or body.get("editorProjectId")
                or editor_pid_qs
                or pm.get("repoId")
                or pm.get("project_id")
                or pm.get("projectId")
            )
            if not editor_pid and request:
                # header explicite (si jamais le front l’envoie)
                hdr_pid = request.headers.get("X-Editor-Project-Id") or request.headers.get("x-editor-project-id")
                if hdr_pid:
                    editor_pid = hdr_pid
            if not editor_pid and request:
                editor_pid = request.query_params.get("editor_pid") or editor_pid
            if not editor_pid and request:
                # fallback: extraction depuis le Referer: .../editor/<pid>
                ref = request.headers.get("referer") or request.headers.get("referrer")
                if isinstance(ref, str):
                    m = re.search(r"/editor/([A-Za-z0-9._:-]+)", ref)
                    if m:
                        editor_pid = m.group(1)
            if editor_pid and not body.get("editor_project_id"):
                body["editor_project_id"] = str(editor_pid)
                body.setdefault("editor_source", "editor")
                print(f"[debug] /gateway/submit editor marker injected → editor_project_id={body['editor_project_id']!r}")
    except Exception as e:
        print(f"[debug] /gateway/submit editor marker detection failed: {e}")


    is_id_call = isinstance(body, dict) and bool(
        (body.get("function_id") or body.get("function_version_id"))
    )

    # === 0bis) 🆕 Mode ID-only: si function_id / function_version_id → charger le bundle publié
    try:
        body = await _maybe_resolve_function_bundle(body or {})
    except HTTPException:
        raise
    except Exception as e:
        raise _http_400(f"Failed to resolve function bundle: {e}")
    
    # === NEW) Backfill function_id à partir de function_version_id (route /gateway/submit uniquement) ===
    try:
        if isinstance(body, dict) and not body.get("function_id"):
            fv_id = body.get("function_version_id") or body.get("functionVersionId")
            if isinstance(fv_id, str) and fv_id.strip():
                fid = (
                    await session.execute(
                        select(FunctionVersion.function_id).where(FunctionVersion.id == fv_id.strip())
                    )
                ).scalar_one_or_none()
                if fid:
                    body["function_id"] = fid
    except Exception as e:
        print(f"[debug] /gateway/submit backfill function_id failed: {e}")

    # === 1) Normalisation → garantir bundle_zip_b64 + entrypoint ===
    try:
        body = _coerce_to_bundle_zip_b64(body or {})
    except HTTPException:
        raise
    except Exception as e:
        raise _http_400(f"Failed to normalize submit payload: {e}")

    # NEW — hydrater env depuis le bundle (pyproject/requirements) si pas déjà fourni
    body = _hydrate_env_from_bundle_zip_in_body(body)

    # === 2) (Optionnel) Injection pyshim selon la forme finale ===
    try:
        if isinstance(body, dict) and "bundle_zip_b64" in body:
            body = _maybe_inject_pyshim_zip(body)
        else:
            body = _maybe_inject_pyshim(body)
            if isinstance(body, dict) and isinstance(body.get("code"), str):
                body = _maybe_inject_pyshim_code(body)
    except Exception as e:
        print(f"[debug] /gateway/submit pyshim injection failed (ignored): {e}")

    # === 3) Debug lisible de CE QUI PART vraiment en exécution ===
    try:
        try:
            ed_dbg = (body.get("editor_project_id") or body.get("editorProjectId")) if isinstance(body, dict) else None
            if ed_dbg:
                print(f"[debug] /gateway/submit editor_project_id={ed_dbg!r} (will be snapshotted into run)")
        except Exception:
            pass
        _debug_print_submit_payload(body, tag="/gateway/submit")
    except Exception:
        try:
            import json as _json
            print(f"[debug] /gateway/submit raw (fallback):\n{_json.dumps(body)[:4000]}")
        except Exception:
            print(f"[debug] /gateway/submit raw (fallback):\n{str(body)[:4000]}")

    # === 4) Enregistrement du run (submitted) ===
    run = await _create_run(session, key=key_auth, body=body)
    if is_demo:
        # Neutralise la facturation/monétisation: aucun débit/redistribution
        run.api_key_id = None
        await session.commit()

    # === 5) Forward à la Gateway distante ===
    parent   = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    path     = _base_path("/gateway/submit")
    params   = {"stream": str(bool(stream)).lower()}
    executor = _resolve_executor(request, body if isinstance(body, dict) else {})

    # --- NEW: snapshot de l'executor dans la colonne JSON `parameters` du Run ---
    try:
        params_json = dict(run.parameters or {})
        params_json["_executor"] = executor  # "modal" ou "cluster"
        run.parameters = params_json
        await session.flush()
    except Exception as e:
        # Ne doit jamais casser un run si la mise à jour échoue
        print(f"[debug] /gateway/submit: unable to snapshot executor for run {run.id}: {e}")

    xsk = _xsk_headers_for(key_auth, body)
    # Si appel par ID → forcer le target en tmp ; sinon → défaut public si rien n'est fourni
    if is_id_call:
        xsk["X-SK-Output-Target"] = "tmp"
    else:
        xsk.setdefault("X-SK-Output-Target", os.getenv("DEFAULT_OUTPUT_TARGET", "tmp"))

    
    if executor == "modal":
        from apis.modal_executor import run_modal_executor
        return await run_modal_executor(
            body=body,
            session=session,
            key_auth=key_auth,
            request=request,
            stream=stream,
            upstream_api_key=upstream_api_key,
            SERVER_BASE=SERVER_BASE,
            xsk=xsk,
            run=run,
            is_id_call=is_id_call,
            params=params,
        )
    else:
        # === executor = cluster (par défaut) ===
        if stream:
            return await _forward_stream(
                "POST",
                path,
                api_key=upstream_api_key or "",
                body=body or {},
                params=params,
                parent_run=parent,
                affinity=affinity,
                run_id=run.id,
                tenant_id=key_auth.tenant_id,
                user_id=key_auth.user_id,
                extra_headers=xsk,
                key_auth=key_auth,   # <-- important pour step 3
                request=request,     # <-- pareil
            )          # <— AJOUT
        else:
            await _mark_started(session, run.id, key_auth.tenant_id)
            try:
                resp = await _forward_json(
                    "POST",
                    path,
                    api_key=upstream_api_key or "",
                    body=body or {},
                    params=params,
                    parent_run=parent,
                    affinity=affinity,
                    extra_headers=xsk,
                )
                try:
                    registered = await _ingest_files_from_result(
                        session,
                        tenant_id=key_auth.tenant_id,
                        user_id=key_auth.user_id,
                        run_id=run.id,
                        result=resp,
                        default_visibility=("tmp" if is_id_call else "public"),
                    )
                    if registered:
                        resp.setdefault("meta", {})["registered_file_ids"] = registered
                except Exception as e:
                    print(f"[files] ingest failed for run {run.id}: {e}")
                resp = await _rewrite_output_urls_for_client(session, key_auth, request, resp)
                await _mark_finished(session, run.id, key_auth.tenant_id, ok=True)
                return JSONResponse(resp)
            except HTTPException as e:
                await _mark_finished(session, run.id, key_auth.tenant_id, ok=False, error=e.detail)
                raise





@router.post("/gateway/submit-file", dependencies=[Depends(_enforce_trusted_clients)])
async def local_submit_file(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    resp = await _http_request(
        "POST", _base_path("/gateway/submit-file"),
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **_xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    return JSONResponse(await _filter_json_async(resp.json()))

@router.post("/gateway/submit-bundle", dependencies=[Depends(_enforce_trusted_clients)])
async def local_submit_bundle(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    body = _maybe_inject_pyshim(body)
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    resp = await _http_request(
        "POST", _base_path("/gateway/submit-bundle"),
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **_xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    return JSONResponse(await _filter_json_async(resp.json()))

@router.post("/gateway/submit-func", dependencies=[Depends(_enforce_trusted_clients)])
async def local_submit_func(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    resp = await _http_request(
        "POST", _base_path("/gateway/submit-func"),
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **_xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    return JSONResponse(await _filter_json_async(resp.json()))

@router.post("/gateway/submit-main-bundle", dependencies=[Depends(_enforce_trusted_clients)])
async def local_submit_main_bundle(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")

    parent   = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    path     = _base_path("/gateway/submit-main-bundle")

    # ======= Injection pyshim + debug =========
    try:
        if isinstance(body, dict) and "bundle_zip_b64" in body:
            # zip bundle → patch + petit aperçu de l’entrypoint
            body = _maybe_inject_pyshim_zip(body)
            import base64, io, zipfile
            zf = zipfile.ZipFile(io.BytesIO(base64.b64decode(body["bundle_zip_b64"])))
            entry = (body.get("entrypoint") or "main.py").lstrip("./")
            if entry not in zf.namelist():
                py = [n for n in zf.namelist() if n.endswith(".py")]
                entry = py[0] if py else "(none)"
            try:
                src = zf.read(entry).decode("utf-8", "ignore")
            except Exception:
                src = ""
            print(f"[debug] /gateway/submit-main-bundle (patched zip) entry={entry}\n{src[:1000]}")
        else:
            # bundle « normal »: files[]/bundle[]
            body = _maybe_inject_pyshim(body)
            # cas exotique: inline code présent
            if isinstance(body, dict) and isinstance(body.get("code"), str):
                body = _maybe_inject_pyshim_code(body)
        # Dump détaillé si helper présent
        try:
            _debug_print_submit_payload(body, tag="/gateway/submit-main-bundle")
        except Exception:
            import json as _json
            mini = None
            try:
                mini = _json.dumps(body)[:4000]
            except Exception:
                mini = str(body)[:4000]
            print(f"[debug] /gateway/submit-main-bundle raw (fallback):\n{mini}")
    except Exception as e:
        print(f"[debug] /gateway/submit-main-bundle pyshim/debug failed: {e}")
    # =========================================

    # Enregistre le run (submitted)
    run = await _create_run(session, key=key_auth, body=body)

    # Appel upstream (non-stream ici)
    await _mark_started(session, run.id, key_auth.tenant_id)
    try:
        resp = await _forward_json(
            "POST", path,
            api_key=api_key, body=body or {}, params=None,
            parent_run=parent, affinity=affinity,
            extra_headers=_xsk_headers_for(key_auth, body),
        )

        # NEW: ingestion artefacts
        try:
            registered = await _ingest_files_from_result(
                session,
                tenant_id=key_auth.tenant_id,
                user_id=key_auth.user_id,
                run_id=run.id,
                result=resp,
            )
            if registered:
                resp.setdefault("meta", {})["registered_file_ids"] = registered
        except Exception as e:
            print(f"[files] ingest failed for run {run.id}: {e}")

        await _mark_finished(session, run.id, key_auth.tenant_id, ok=True)
        return JSONResponse(resp)
    except HTTPException as e:
        await _mark_finished(session, run.id, key_auth.tenant_id, ok=False, error=e.detail)
        raise


@router.post("/gateway/submit-main-file", dependencies=[Depends(_enforce_trusted_clients)])
async def local_submit_main_file(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")

    parent   = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    path     = _base_path("/gateway/submit-main-file")

    # ======= Injection pyshim + debug =========
    try:
        if isinstance(body, dict) and "bundle_zip_b64" in body:
            # Certains clients peuvent envoyer un zip même ici
            body = _maybe_inject_pyshim_zip(body)
            import base64, io, zipfile
            zf = zipfile.ZipFile(io.BytesIO(base64.b64decode(body["bundle_zip_b64"])))
            entry = (body.get("entrypoint") or "main.py").lstrip("./")
            if entry not in zf.namelist():
                py = [n for n in zf.namelist() if n.endswith(".py")]
                entry = py[0] if py else "(none)"
            try:
                src = zf.read(entry).decode("utf-8", "ignore")
            except Exception:
                src = ""
            print(f"[debug] /gateway/submit-main-file (patched zip) entry={entry}\n{src[:1000]}")
        else:
            # single-file ou équivalent permissif
            body = _maybe_inject_pyshim(body)
            if isinstance(body, dict) and isinstance(body.get("code"), str):
                body = _maybe_inject_pyshim_code(body)
        # Dump détaillé si helper présent
        try:
            _debug_print_submit_payload(body, tag="/gateway/submit-main-file")
        except Exception:
            import json as _json
            mini = None
            try:
                mini = _json.dumps(body)[:4000]
            except Exception:
                mini = str(body)[:4000]
            print(f"[debug] /gateway/submit-main-file raw (fallback):\n{mini}")
    except Exception as e:
        print(f"[debug] /gateway/submit-main-file pyshim/debug failed: {e}")
    # =========================================

    # Enregistre le run (submitted)
    run = await _create_run(session, key=key_auth, body=body)

    # Appel upstream (non-stream ici)
    await _mark_started(session, run.id, key_auth.tenant_id)
    try:
        resp = await _http_request(
            "POST", path,
            headers={**{
                "X-API-Key": api_key,
                "X-Parent-Run-Id": parent or "",
                "X-Affinity-Group": affinity or "",
                "Content-Type": "application/json",
                "Accept": "application/json",
            }, **_xsk_headers_for(key_auth, body)},
            json_body=body or {}, params=None
        )
        resp_json = await _filter_json_async(resp_json)

        # NEW: ingestion artefacts
        try:
            registered = await _ingest_files_from_result(
                session,
                tenant_id=key_auth.tenant_id,
                user_id=key_auth.user_id,
                run_id=run.id,
                result=resp_json,
            )
            if registered:
                resp_json.setdefault("meta", {})["registered_file_ids"] = registered
        except Exception as e:
            print(f"[files] ingest failed for run {run.id}: {e}")
        resp_json = await _rewrite_output_urls_for_client(session, key_auth, request, resp_json)
        await _mark_finished(session, run.id, key_auth.tenant_id, ok=True)
        return JSONResponse(resp_json)
    except HTTPException as e:
        await _mark_finished(session, run.id, key_auth.tenant_id, ok=False, error=e.detail)
        raise

@router.post("/gateway/push-golden", dependencies=[Depends(_enforce_trusted_clients)])
async def local_push_golden(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = _current_parent_run_id()
    affinity = _affinity_for_parent(parent)
    return JSONResponse(await _forward_json("POST", _base_path("/gateway/push-golden"), api_key=api_key, body=body or {}, parent_run=parent, affinity=affinity))

# ============================ METRICS / INSIGHTS =============================

@router.get("/gateway/ray/workers/summary", dependencies=[Depends(_enforce_trusted_clients)])
async def local_workers_summary(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await _forward_json("GET", _base_path("/gateway/ray/workers/summary"), api_key=api_key)

@router.get("/gateway/ray/workers/counts", dependencies=[Depends(_enforce_trusted_clients)])
async def local_workers_counts(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await _forward_json("GET", _base_path("/gateway/ray/workers/counts"), api_key=api_key)

@router.get("/gateway/ray/resources", dependencies=[Depends(_enforce_trusted_clients)])
async def local_resources(
    name: str = Query(default="CPU"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await _forward_json("GET", _base_path("/gateway/ray/resources"), api_key=api_key, params={"name": name})

@router.get("/gateway/ray/nodes", dependencies=[Depends(_enforce_trusted_clients)])
async def local_nodes(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    api_key = _extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await _forward_json("GET", _base_path("/gateway/ray/nodes"), api_key=api_key)


# ============================ DL RESOLVER + LINKS ============================

def _sanitize_logical_path(p: str) -> str:
    p = (p or "").replace("\\", "/").lstrip("/")
    # on refuse toute tentative d'escape
    if ".." in p or p.startswith("/"):
        raise HTTPException(400, "Invalid path")
    # n’autoriser que tmp|public|private en première composante
    top = p.split("/", 1)[0].lower()
    if top not in ("tmp", "public", "private"):
        raise HTTPException(400, "Unsupported root (must be tmp/public/private)")
    return p

def _mint_dl_token(bucket_class: str, object_key: str, *, ttl_seconds: int) -> str:
    exp = utcnow() + timedelta(seconds=int(ttl_seconds))
    claims = {
        "b": bucket_class,             # logical bucket class: tmp|public|private
        "k": object_key,               # logical object key (le reste du chemin)
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(claims, DOWNLOAD_JWT_SECRET, algorithm="HS256")

@router.get("/gateway/resolve", dependencies=[Depends(_enforce_trusted_clients)])
async def gateway_resolve(
    path: str = Query(..., description="Logical path starting with tmp/|public/|private/"),
    disposition: str = Query("inline", regex="^(inline|attachment)$"),
):
    """
    Transforme un chemin logique (tmp/public/private/...) en une URL courte /dl/{token}/content
    consommable par les workers externes (Modal, etc.).
    """
    logical = _sanitize_logical_path(path)
    bucket_class, _, rest = logical.partition("/")
    if not rest:
        raise HTTPException(400, "Path is incomplete")
    token = _mint_dl_token(bucket_class, logical, ttl_seconds=DOWNLOAD_JWT_TTL_SECONDS)
    return {
        "ok": True,
        "url": f"/dl/{token}/content?disposition={disposition}",
        "expires_in": DOWNLOAD_JWT_TTL_SECONDS,
        "bucket_class": bucket_class,
        "object_key": logical,
    }

@router.get("/dl/{token}/content")
async def dl_content(
    token: str,
    disposition: str = Query("inline", regex="^(inline|attachment)$"),
):
    """
    Décode le token, récupère l’objet depuis MinIO en streaming, renvoie le fichier
    (sans lecture intégrale en mémoire).
    """
    try:
        claims = jwt.decode(token, DOWNLOAD_JWT_SECRET, algorithms=["HS256"])
        logical = str(claims.get("k") or "")
        bucket_class = str(claims.get("b") or "")
        if not logical or bucket_class not in ("tmp","public","private"):
            raise ValueError("claims invalid")
    except Exception:
        raise HTTPException(401, "Invalid or expired download token")

    # Dans notre schéma, tout est stocké dans le même bucket physique MINIO_BUCKET,
    # avec la "classe" en tête de la clé (tmp/... public/... private/...)
    s3_bucket = MINIO_BUCKET
    s3_key = logical  # la clé logique sert telle quelle

    s3 = _s3_client_internal()
    loop = asyncio.get_running_loop()
    try:
        obj = await loop.run_in_executor(None, lambda: s3.get_object(Bucket=s3_bucket, Key=s3_key))
    except Exception:
        raise HTTPException(404, "Object not found")

    content_type = obj.get("ContentType") or "application/octet-stream"
    filename = os.path.basename(s3_key)
    body = obj["Body"]

    async def _gen():
        try:
            while True:
                chunk = await asyncio.to_thread(body.read, 1024 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            try:
                body.close()
            except Exception:
                pass

    headers = {
        "Content-Type": content_type,
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{filename}",
        "Cache-Control": "private, max-age=0",
    }
    return StreamingResponse(_gen(), headers=headers, media_type=content_type)


@router.get("/files/resolve", dependencies=[Depends(_enforce_trusted_clients)])
async def files_resolve(
    path: str = Query(..., description="Chemin logique tmp/|public/|private/…"),
    mode: str = Query("presign", regex="^(dl|presign)$"),              # par défaut => presign
    minutes: int = Query(60, ge=1, le=10080),
    disposition: str = Query("attachment", regex="^(inline|attachment)$"),
    request: Request = None,
    session: AsyncSession = Depends(get_session),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """
    Résout un chemin logique vers:
      - mode=presign -> URL S3 présignée (bypass Cloudflare, idéal pour Modal)
      - mode=dl      -> lien court /dl/{token}/content (fallback via ton domaine)
    """
    # make_file_link_from_path attend "<bucket>/<object_key>", ce que fournit 'path'
    if mode == "presign":
        out = await make_file_link_from_path(
            path=path,
            session=session,
            key=key_auth,               # contrôle tenant/user
            presign=True,
            minutes=minutes,
            disposition=disposition,
            request=request,
        )
        return {
            "ok": True,
            "url": out["url"],          # URL S3 signée
            "expires_in": out["expires_minutes"] * 60,
            "mode": "presign",
        }
    else:
        out = await make_file_link_from_path(
            path=path,
            session=session,
            key=key_auth,
            presign=False,
            minutes=minutes,
            disposition=disposition,
            request=request,
        )
        # `link` est souvent relatif → on renvoie l’URL telle quelle, Modal saura la rendre absolue via SK_API_BASE
        return {
            "ok": True,
            "url": out["link"],         # /dl/{token}/content
            "expires_in": out["expires_minutes"] * 60,
            "mode": "dl",
        }


# ---------------------------------------------------------------------------
#  SSE : exécution Modal avec streaming de logs
# ---------------------------------------------------------------------------

@router.get("/modal/run-stream")
async def modal_run_stream(
    request: Request,
    public_url: str = Query(..., description="Lien public (share_link/content) vers le fichier"),
    private_url: str = Query(..., description="Lien privé /files/{fid}/download avec X-API-Key"),
):
    """
    Endpoint SSE qui stream les logs de l'exécution Modal.

    - Le front ouvre un EventSource sur cette URL
    - Chaque `yield` côté backend devient un event `message`
    """

    async def event_generator():
        try:
            async for line in modal_bridge.stream_modal_job_logs(
                public_url=public_url,
                private_url=private_url,
            ):
                # Debug: ce que renvoie réellement le bridge Modal
                print(f"[debug][modal-run-stream][bridge→gateway] raw_line={line!r}")

                # Si le client a fermé la connexion, on arrête
                if await request.is_disconnected():
                    print("[debug][modal-run-stream] client disconnected, stop streaming")
                    break

                # 👉 IMPORTANT : envoyer des BYTES + faire un petit yield coopératif
                payload = f"data: {line}\n\n".encode("utf-8")
                print(
                    "[debug][modal-run-stream][gateway→client] "
                    f"bytes={len(payload)} preview={payload[:120]!r}"
                )
                yield payload
                await asyncio.sleep(0)  # force la main à l’event loop

        except Exception as exc:
            # Event SSE nommé "error" avec le message JSON-ifié
            payload = json.dumps({"error": str(exc)})
            print(f"[debug][modal-run-stream] exception while streaming: {payload}")
            yield (
                "event: error\n"
                f"data: {payload}\n\n"
            ).encode("utf-8")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            # 👉 Headers SSE “classiques” pour éviter le buffering
            "Content-Type": "text/event-stream; charset=utf-8",
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )