# apis/gateway/routes/download.py
"""
Download and file resolution routes for gateway API.
"""
from __future__ import annotations

import asyncio
import os
import unicodedata
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from core import ApiKey, get_session, SETTINGS, FileAsset
from core import dep_api_key
from sqlalchemy import select
from apis.s3_api import make_file_link_from_path

from ..config import DOWNLOAD_JWT_SECRET, DOWNLOAD_JWT_TTL_SECONDS, MINIO_BUCKET
from ..helpers.auth import enforce_trusted_clients
from ..helpers.s3 import s3_client_internal
from ..helpers.url import sanitize_logical_path, mint_dl_token


def _get_s3_key_variants(s3_key: str) -> list:
    """
    Generate Unicode normalization variants of an S3 key.
    macOS uses NFD (decomposed), Windows/Linux use NFC (composed).
    Also handles apostrophe variants (' U+0027 vs ' U+2019).
    Returns list of unique key variants to try.
    """
    # Apostrophe variants mapping - use explicit Unicode escapes to avoid encoding issues
    APOSTROPHE_ASCII = "'"       # U+0027 (ASCII apostrophe)
    APOSTROPHE_TYPO = "\u2019"   # U+2019 (typographic apostrophe, macOS)

    def _with_apostrophe_variants(key: str) -> list:
        """Generate variants with different apostrophe styles."""
        variants = [key]
        # Try swapping apostrophe types
        if APOSTROPHE_ASCII in key:
            alt = key.replace(APOSTROPHE_ASCII, APOSTROPHE_TYPO)
            if alt not in variants:
                variants.append(alt)
        if APOSTROPHE_TYPO in key:
            alt = key.replace(APOSTROPHE_TYPO, APOSTROPHE_ASCII)
            if alt not in variants:
                variants.append(alt)
        return variants

    all_variants = []

    # Start with original and apostrophe variants
    for base in _with_apostrophe_variants(s3_key):
        if base not in all_variants:
            all_variants.append(base)

        # NFD (decomposed) - macOS style
        nfd = unicodedata.normalize("NFD", base)
        if nfd not in all_variants:
            all_variants.append(nfd)

        # NFC (composed) - Windows/Linux style
        nfc = unicodedata.normalize("NFC", base)
        if nfc not in all_variants:
            all_variants.append(nfc)

    return all_variants


router = APIRouter()


@router.get("/gateway/resolve")
async def gateway_resolve(
    path: str = Query(..., description="Logical path starting with tmp/|public/|private/"),
    disposition: str = Query("inline", pattern="^(inline|attachment)$"),
    request: Request = None,
    key_auth: ApiKey = Depends(dep_api_key),
):
    """
    Transform a logical path (tmp/public/private/...) to a short URL /dl/{token}/content
    consumable by external workers (Modal, etc.).

    Requires API key authentication instead of IP-based trust (for Modal access).
    """
    logical = sanitize_logical_path(path)
    bucket_class, _, rest = logical.partition("/")
    if not rest:
        raise HTTPException(400, "Path is incomplete")
    token = mint_dl_token(bucket_class, logical, ttl_seconds=DOWNLOAD_JWT_TTL_SECONDS)
    return {
        "ok": True,
        "url": f"/api/dl/{token}/content?disposition={disposition}",
        "expires_in": DOWNLOAD_JWT_TTL_SECONDS,
        "bucket_class": bucket_class,
        "object_key": logical,
    }


@router.get("/dl/{token}/content")
async def dl_content(
    token: str,
    disposition: str = Query("inline", pattern="^(inline|attachment)$"),
    session: AsyncSession = Depends(get_session),
):
    """
    Decode the token, retrieve the object from MinIO in streaming, return the file.

    Supports two JWT formats:
    1. Gateway format: {b: bucket_class, k: object_key, exp: timestamp}
       - Used by /gateway/resolve for Modal file access
       - Encoded with DOWNLOAD_JWT_SECRET
    2. S3 API format: {typ: "download", fid: file_id, sub: user_id, iat, exp, iss, aud}
       - Used by POST /files/{id}/share for frontend downloads
       - Encoded with SETTINGS.jwt_secret
    """
    s3_bucket = None
    s3_key_base = None

    # Try gateway format first (DOWNLOAD_JWT_SECRET, claims: {b, k, exp})
    try:
        claims = jwt.decode(token, DOWNLOAD_JWT_SECRET, algorithms=["HS256"])
        logical = str(claims.get("k") or "")
        bucket_class = str(claims.get("b") or "")
        if logical and bucket_class in ("tmp", "public", "private"):
            s3_bucket = bucket_class
            # logical = "tmp/foo/bar.png" -> s3_key = "foo/bar.png"
            _, s3_key_base = logical.split("/", 1) if "/" in logical else (bucket_class, logical)
    except Exception:
        pass

    # If gateway format failed, try S3 API format (SETTINGS.jwt_secret, claims: {typ, fid, sub, ...})
    if not s3_bucket or not s3_key_base:
        try:
            claims = jwt.decode(
                token,
                SETTINGS.jwt_secret,
                algorithms=["HS256"],
                audience=f"{SETTINGS.service_name}:download",
                issuer=SETTINGS.service_name,
            )
            file_id = claims.get("fid")
            if file_id:
                # Lookup FileAsset to get bucket and object_key
                fa = (await session.execute(
                    select(FileAsset).where(FileAsset.id == file_id)
                )).scalars().first()
                if fa and fa.status == "completed":
                    s3_bucket = fa.bucket
                    s3_key_base = fa.object_key
        except Exception:
            pass

    # If both formats failed, return error
    if not s3_bucket or not s3_key_base:
        raise HTTPException(401, "Invalid or expired download token")

    s3 = s3_client_internal()
    loop = asyncio.get_running_loop()

    # Try different Unicode normalization variants (macOS uses NFD, Windows/Linux use NFC)
    # This handles filenames like "Capture d'écran" which may be stored differently
    key_variants = _get_s3_key_variants(s3_key_base)
    obj = None
    last_error = None
    used_key = s3_key_base

    for s3_key in key_variants:
        try:
            obj = await loop.run_in_executor(None, lambda k=s3_key: s3.get_object(Bucket=s3_bucket, Key=k))
            used_key = s3_key
            if s3_key != s3_key_base:
                print(f"[dl_content] Found object with normalized key: {s3_key!r} (original: {s3_key_base!r})")
            break
        except Exception as e:
            last_error = e
            continue

    if obj is None:
        print(f"[dl_content] S3 get_object failed for all variants: bucket={s3_bucket!r}, key={s3_key_base!r}, error={last_error}")
        raise HTTPException(404, f"Object not found: {s3_key_base}")

    content_type = obj.get("ContentType") or "application/octet-stream"
    filename = os.path.basename(used_key)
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

    # RFC 5987: filename* requires percent-encoding for non-ASCII characters
    filename_encoded = quote(filename, safe='')
    headers = {
        "Content-Type": content_type,
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{filename_encoded}",
        "Cache-Control": "private, max-age=0",
    }
    return StreamingResponse(_gen(), headers=headers, media_type=content_type)


@router.get("/files/resolve", dependencies=[Depends(enforce_trusted_clients)])
async def files_resolve(
    path: str = Query(..., description="Logical path tmp/|public/|private/…"),
    mode: str = Query("presign", pattern="^(dl|presign)$"),
    minutes: int = Query(60, ge=1, le=10080),
    disposition: str = Query("attachment", pattern="^(inline|attachment)$"),
    request: Request = None,
    session: AsyncSession = Depends(get_session),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """
    Resolve a logical path to:
      - mode=presign -> Presigned S3 URL (bypass Cloudflare, ideal for Modal)
      - mode=dl      -> Short link /dl/{token}/content (fallback via your domain)
    """
    if mode == "presign":
        out = await make_file_link_from_path(
            path=path,
            session=session,
            key=key_auth,
            presign=True,
            minutes=minutes,
            disposition=disposition,
            request=request,
        )
        return {
            "ok": True,
            "url": out["url"],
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
        return {
            "ok": True,
            "url": out["link"],
            "expires_in": out["expires_minutes"] * 60,
            "mode": "dl",
        }
