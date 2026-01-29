# apis/gateway/services/files.py
"""
File artifact ingestion service.
"""
from __future__ import annotations

import datetime
import os
import uuid
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core import FileAsset, utcnow
from apis.s3_api import complete_multipart_from_manifest

from ..config import BUCKET_PUBLIC, BUCKET_PRIVATE, BUCKET_TMP


def visibility_to_bucket(v: str) -> str:
    """Map visibility to bucket name."""
    v = (v or "").strip().lower()
    if v == "public":
        return BUCKET_PUBLIC
    if v == "tmp":
        return BUCKET_TMP
    return BUCKET_PRIVATE


def safe_filename(name: Optional[str]) -> str:
    """Sanitize a filename."""
    base = (name or "file.bin").strip() or "file.bin"
    base = os.path.basename(base)[:180]
    return base or "file.bin"


def output_object_key(*, tenant_id: str, owner_id: str, asset_kind: str, filename: str) -> str:
    """Build an object key for output files."""
    now = datetime.datetime.now(tz=datetime.timezone.utc)
    y = now.strftime("%Y")
    m = now.strftime("%m")
    fname = safe_filename(filename)
    return f"{tenant_id}/{asset_kind}/{y}/{m}/{owner_id}/{uuid.uuid4().hex}/{fname}"


def extract_file_candidates(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Extract file descriptors from a result payload.
    Supported keys: 'uploaded', 'uploads', 'files', 'artifacts', 'output_files'
    """
    if not isinstance(payload, dict):
        return []

    def _pick(d: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
        for k in ("uploaded", "uploads", "files", "artifacts", "output_files"):
            v = d.get(k)
            if isinstance(v, list) and all(isinstance(x, dict) for x in v):
                return v
        return None

    cand = _pick(payload)
    if cand:
        return cand

    for subk in ("value", "result", "outputs", "meta", "data"):
        sub = payload.get(subk)
        if isinstance(sub, dict):
            cand = _pick(sub)
            if cand:
                return cand

    return []


def parse_bucket_key_from_desc(d: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """
    Try to deduce (s3_bucket, s3_key) from a descriptor.
    Supports various shapes.
    """
    bucket = None
    key = None

    if isinstance(d.get("s3_bucket"), str) and isinstance(d.get("s3_key"), str):
        return d["s3_bucket"], d["s3_key"]
    if isinstance(d.get("bucket"), str) and isinstance(d.get("object_key"), str):
        return d["bucket"], d["object_key"]
    if isinstance(d.get("bucket"), str) and isinstance(d.get("key"), str):
        return d["bucket"], d["key"]

    url = d.get("url") or d.get("s3_url") or d.get("download_url")
    if isinstance(url, str):
        if url.startswith("s3://"):
            try:
                u = urlparse(url)
                path = (u.path or "").lstrip("/")
                parts = path.split("/", 1)
                if u.netloc and len(parts) == 2:
                    return u.netloc, path
            except Exception:
                pass
        else:
            try:
                u = urlparse(url)
                path = (u.path or "").lstrip("/")
                parts = path.split("/", 1)
                if len(parts) == 2:
                    return parts[0], parts[1]
            except Exception:
                pass

    return bucket, key


async def ingest_files_from_result(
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
    """
    user_fallback = user_id or "00000000-0000-0000-0000-000000000000"
    files = extract_file_candidates(result)
    if not files:
        return []

    created_ids: List[str] = []

    for desc in files:
        if not isinstance(desc, dict):
            continue

        # Fast-path: pre-existing FileAsset reference
        file_id = (desc.get("file_id") or desc.get("id") or "").strip()
        if file_id:
            existing_by_id = (await session.execute(
                select(FileAsset).where(FileAsset.id == file_id)
            )).scalars().first()
            if existing_by_id:
                created_ids.append(existing_by_id.id)
                continue

        # Visibility
        raw_visibility = (
            desc.get("visibility")
            or desc.get("access")
            or desc.get("scope")
            or default_visibility
        )
        visibility = (str(raw_visibility).strip().lower() or default_visibility)
        if visibility not in ("private", "public", "tmp"):
            visibility = default_visibility
        bucket_class = visibility

        if (
            not desc.get("key")
            and not desc.get("object_key")
            and not desc.get("url")
            and isinstance(desc.get("bucket"), str)
            and desc["bucket"].lower() in ("private", "public", "tmp")
        ):
            bucket_class = desc["bucket"].lower()

        # S3 meta
        s3_bucket, s3_key = parse_bucket_key_from_desc(desc)

        # Identifiers
        sha256 = (
            desc.get("sha256")
            or desc.get("checksum")
            or desc.get("sha")
            or desc.get("sha-256")
            or desc.get("checksum_sha256")
        )

        size_bytes_val = desc.get("size_bytes", desc.get("size", 0))
        try:
            size_bytes = int(size_bytes_val) if size_bytes_val is not None else 0
        except (TypeError, ValueError):
            try:
                size_bytes = int(float(size_bytes_val))
            except Exception:
                size_bytes = 0

        # Object key
        object_key = (
            desc.get("object_key")
            or desc.get("key")
            or (s3_key or "")
        )
        if not object_key:
            url_like = desc.get("s3_url") or desc.get("url") or desc.get("path") or desc.get("filepath")
            if isinstance(url_like, str) and url_like.startswith("s3://"):
                try:
                    without_scheme = url_like[5:]
                    parts = without_scheme.split("/", 1)
                    object_key = parts[1] if len(parts) == 2 else ""
                except Exception:
                    object_key = ""

        if object_key.startswith("/"):
            object_key = object_key.lstrip("/")

        if not object_key:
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
            object_key = f"runs/{run_id or 'unknown-run'}/artifacts/{uuid.uuid4().hex}"

        # Handle multipart upload
        mpu = desc.get("multipart_upload")
        if mpu and isinstance(mpu, dict) and mpu.get("upload_id") and mpu.get("parts"):
            try:
                raw_parts = mpu.get("parts") or []
                parts: List[Dict[str, object]] = []
                for p in raw_parts:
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
                    s3_bucket, s3_key = bucket_class, object_key
            except Exception:
                pass

        # Dedupe
        existing = (await session.execute(
            select(FileAsset).where(
                FileAsset.bucket == bucket_class,
                FileAsset.object_key == object_key,
            )
        )).scalars().first()
        if existing:
            created_ids.append(existing.id)
            continue

        # Ancillary fields
        content_type = (
            desc.get("content_type")
            or desc.get("mime_type")
            or desc.get("mimetype")
            or desc.get("mime")
            or "application/octet-stream"
        )
        etag = desc.get("etag") or desc.get("md5")
        filename = (
            desc.get("filename")
            or desc.get("original_filename")
            or desc.get("name")
            or os.path.basename(object_key)
            or "file"
        )
        asset_kind = (desc.get("asset_kind") or desc.get("kind") or desc.get("type") or default_asset_kind).strip() or default_asset_kind

        # Insert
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
            existing = (await session.execute(
                select(FileAsset).where(
                    FileAsset.bucket == bucket_class,
                    FileAsset.object_key == object_key,
                )
            )).scalars().first()
            if existing:
                created_ids.append(existing.id)
            else:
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
