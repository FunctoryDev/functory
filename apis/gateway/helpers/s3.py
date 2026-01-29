# apis/gateway/helpers/s3.py
"""
S3/MinIO helpers for gateway API.
"""
from __future__ import annotations

import asyncio
import base64
import io
import os
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import boto3
import httpx
from botocore.config import Config as BotoConfig
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import FunctionVersion
from ..config import MAX_INGEST_SIZE_MB


def s3_client_internal():
    """
    Internal S3 client (MinIO) for server-to-server reads.
    Aligned with apis/s3_api._s3_client(purpose="internal").
    """
    endpoint = os.getenv("MINIO_INTERNAL_ENDPOINT",
              os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000"))
    region = os.getenv("S3_REGION", "us-east-1")
    ak = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    sk = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    use_ssl = endpoint.lower().startswith("https://")
    verify_tls = (os.getenv("S3_VERIFY", "true").lower() in ("1", "true", "yes", "on")) if use_ssl else False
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


async def list_objects_all(s3, bucket: str, prefix: str) -> List[Dict[str, Any]]:
    """List all objects under prefix (key, size, ETag, LastModified)."""
    loop = asyncio.get_running_loop()

    def _do():
        paginator = s3.get_paginator("list_objects_v2")
        out = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for c in page.get("Contents", []):
                out.append(c)
        return out

    return await loop.run_in_executor(None, _do)


async def get_object_bytes(s3, bucket: str, key: str) -> bytes:
    """Get object content as bytes."""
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


async def load_bundle_from_function_ref(
    session: AsyncSession,
    *,
    function_id: Optional[str] = None,
    function_version_id: Optional[str] = None,
) -> Tuple[str, str]:
    """
    Load from the latest FunctionVersion (or given FV):
    - Build an in-memory ZIP containing all files under storage.prefix
    - Return (bundle_zip_b64, entrypoint)
    """
    # 1) Resolve the FunctionVersion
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
        # Take the latest version by version DESC (format yyyymmdd-hhmmss)
        fv = (await session.execute(
            select(FunctionVersion)
            .where(FunctionVersion.function_id == function_id)
            .order_by(FunctionVersion.version.desc())
        )).scalars().first()
        if not fv:
            raise HTTPException(404, f"No versions found for function {function_id!r}")

    manifest = fv.manifest or {}
    storage = manifest.get("storage") or {}
    bucket = storage.get("bucket")
    prefix = (storage.get("prefix") or "").lstrip("/")
    entry = storage.get("entrypoint") or "main.py"
    if not (bucket and prefix):
        raise HTTPException(500, "FunctionVersion manifest.storage is incomplete (bucket/prefix missing)")

    # 2) List & retrieve S3 objects under prefix
    s3 = s3_client_internal()
    objs = await list_objects_all(s3, bucket, prefix)
    if not objs:
        raise HTTPException(404, f"No objects under s3://{bucket}/{prefix}")

    # 3) Build ZIP in memory
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for o in objs:
            key = o.get("Key")
            if not key or not key.startswith(prefix):
                continue
            rel = key[len(prefix):].lstrip("/")
            if not rel or rel.endswith("/"):
                continue
            data = await get_object_bytes(s3, bucket, key)
            zf.writestr(rel, data)

    bundle_b64 = base64.b64encode(bio.getvalue()).decode("ascii")
    return bundle_b64, entry


async def put_bytes_to_s3(
    *,
    bucket: str,
    key: str,
    data: bytes,
    content_type: str = "application/octet-stream"
) -> Tuple[str, Optional[str], int]:
    """Upload bytes to MinIO (boto3) in thread, returns (bucket, etag, size)."""
    s3 = s3_client_internal()
    size = len(data)
    loop = asyncio.get_running_loop()

    def _do():
        resp = s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)
        return (resp.get("ETag") or "").strip('"') if isinstance(resp, dict) else None

    etag = await loop.run_in_executor(None, _do)
    return bucket, etag, size


async def download_url_bytes(
    url: str,
    *,
    max_mb: int = MAX_INGEST_SIZE_MB,
    timeout: float = 60.0
) -> Tuple[bytes, Optional[str]]:
    """Download a URL into memory with limit; returns (bytes, content_type)."""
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
