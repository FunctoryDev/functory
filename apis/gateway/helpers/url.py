# apis/gateway/helpers/url.py
"""
URL rewriting and presigning helpers for gateway API.
"""
from __future__ import annotations

import os
from datetime import timedelta
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from core import ApiKey, utcnow
from apis.s3_api import make_file_link_from_path

from ..config import (
    PRESIGN_TTL_MINUTES,
    DOWNLOAD_JWT_SECRET,
    DOWNLOAD_JWT_TTL_SECONDS,
)


def is_logical_path(s: str) -> bool:
    """Check if a string is a logical path (tmp/, public/, or private/)."""
    try:
        s = (s or "").strip()
        return s.startswith("tmp/") or s.startswith("public/") or s.startswith("private/")
    except Exception:
        return False


def sanitize_logical_path(p: str) -> str:
    """Sanitize and validate a logical path."""
    p = (p or "").replace("\\", "/").lstrip("/")
    if ".." in p or p.startswith("/"):
        raise HTTPException(400, "Invalid path")
    top = p.split("/", 1)[0].lower()
    if top not in ("tmp", "public", "private"):
        raise HTTPException(400, "Unsupported root (must be tmp/public/private)")
    return p


def mint_dl_token(bucket_class: str, object_key: str, *, ttl_seconds: int) -> str:
    """Create a JWT token for downloading files."""
    exp = utcnow() + timedelta(seconds=int(ttl_seconds))
    claims = {
        "b": bucket_class,
        "k": object_key,
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(claims, DOWNLOAD_JWT_SECRET, algorithm="HS256")


async def presign_from_logical_path(
    *,
    session: AsyncSession,
    key: ApiKey,
    logical_path: str,
    minutes: int = PRESIGN_TTL_MINUTES,
    disposition: str = "attachment",
    filename: Optional[str] = None,
    request: Optional[Request] = None,
) -> str:
    """
    Call make_file_link_from_path to get a presigned S3 URL.
    Returns the direct S3 URL (string).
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


async def inject_presigned_urls_into_args(
    *,
    body: Dict[str, Any],
    session: AsyncSession,
    key: ApiKey,
    request: Optional[Request],
) -> Dict[str, Any]:
    """
    Traverse main_args / main_kwargs and replace any logical file marker
    with a {kind:'url', url:'<S3 presign>'} descriptor.
    """
    if not isinstance(body, dict):
        return body

    def _combine(kind: str, path: str) -> str:
        p = (path or "").lstrip("/")
        return f"{kind}/{p}" if p else kind

    async def _transform(x):
        # String "tmp/...|public/...|private/..."
        if isinstance(x, str) and is_logical_path(x):
            u = await presign_from_logical_path(session=session, key=key, logical_path=x, request=request)
            return {"kind": "url", "url": u, "original_path": x}

        # Dicts
        if isinstance(x, dict):
            # _type=FilePath with path
            try:
                if (x.get("_type", "") or "").lower() == "filepath" and isinstance(x.get("path"), str):
                    lp = str(x["path"])
                    if is_logical_path(lp):
                        u = await presign_from_logical_path(session=session, key=key, logical_path=lp, request=request)
                        return {"kind": "url", "url": u, "original_path": lp}
            except Exception:
                pass

            # kind = tmp|public|private + path
            try:
                k = (x.get("kind") or "").strip().lower()
                p = x.get("path")
                if k in ("tmp", "public", "private") and isinstance(p, str):
                    lp = _combine(k, p)
                    u = await presign_from_logical_path(session=session, key=key, logical_path=lp, request=request)
                    return {"kind": "url", "url": u, "original_path": lp}
            except Exception:
                pass

            # kind = path
            try:
                if (x.get("kind") or "").strip().lower() == "path" and isinstance(x.get("path"), str):
                    lp = str(x["path"])
                    if is_logical_path(lp):
                        u = await presign_from_logical_path(session=session, key=key, logical_path=lp, request=request)
                        return {"kind": "url", "url": u, "original_path": lp}
            except Exception:
                pass

            # Recurse
            out = {}
            for k2, v2 in x.items():
                out[k2] = await _transform(v2)
            return out

        # List/tuple
        if isinstance(x, (list, tuple)):
            return type(x)([await _transform(v) for v in x])

        return x

    nb = dict(body)
    if isinstance(nb.get("main_args"), list):
        nb["main_args"] = await _transform(nb["main_args"])
    if isinstance(nb.get("main_kwargs"), dict):
        nb["main_kwargs"] = await _transform(nb["main_kwargs"])
    return nb


async def rewrite_output_urls_for_client(
    session: AsyncSession,
    key: ApiKey,
    request: Optional[Request],
    payload: Any,
) -> Any:
    """
    Rewrite S3 descriptors in output to include presigned URLs.
    """
    async def _rewrite(x: Any) -> Any:
        if isinstance(x, dict):
            bucket = None
            objkey = None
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
                    out = dict(x)
                    out["_type"] = out.get("_type") or "s3file"
                    out["bucket"] = bucket
                    out["key"] = objkey
                    out["url"] = f"s3://{bucket}/{objkey}"
                    out["presigned_url"] = str(link.get("url") or "")
                    return out
                except Exception:
                    return x
            return {k: await _rewrite(v) for k, v in x.items()}

        if isinstance(x, (list, tuple)):
            return type(x)([await _rewrite(v) for v in x])

        return x

    return await _rewrite(payload)


def xsk_headers_for(key: ApiKey, body: Optional[Dict[str, Any]]) -> Dict[str, str]:
    """
    Build X-SK-* headers from ApiKey and (optional) body.output.
    Priority on executor side: headers > body.output.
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
