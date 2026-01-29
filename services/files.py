# services/files.py
"""
Routes for user file management:
- List files with pagination
- Get file details
- Generate share links
- Storage stats
"""
from __future__ import annotations

import os
import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from jose import jwt

from core import (
    get_session, utcnow,
    dep_jwt_user,
    User, FileAsset, SETTINGS,
)

# S3 client
try:
    from apis.s3_api import _s3_client, BUCKET_PUBLIC, BUCKET_PRIVATE, BUCKET_TMP
except Exception:
    _s3_client = None
    BUCKET_PUBLIC = "public"
    BUCKET_PRIVATE = "private"
    BUCKET_TMP = "tmp"

router = APIRouter(prefix="/me/files", tags=["files"])


# ============================================================================
# Pydantic Models
# ============================================================================

class FileAssetOut(BaseModel):
    id: str
    bucket: str
    object_key: str
    asset_kind: str
    visibility: str
    content_type: str
    size_bytes: int
    filename: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    status: str
    etag: Optional[str] = None
    sha256: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class FilesListResponse(BaseModel):
    items: List[FileAssetOut]
    total: int
    offset: int
    limit: int


class StorageStatsResponse(BaseModel):
    total_files: int
    total_size_bytes: int
    total_size_mb: float
    by_bucket: Dict[str, Dict[str, Any]]
    by_asset_kind: Dict[str, Dict[str, Any]]


class ShareLinkResponse(BaseModel):
    share_url: str
    expires_at: str
    expires_in_minutes: int


# ============================================================================
# Helpers
# ============================================================================

def _file_to_dict(fa: FileAsset) -> Dict[str, Any]:
    """Convert FileAsset to response dict."""
    metadata = getattr(fa, "metadata_json", None) or {}
    filename = metadata.get("filename") or (
        fa.object_key.rsplit("/", 1)[-1] if fa.object_key else "file"
    )
    return {
        "id": fa.id,
        "bucket": fa.bucket,
        "object_key": fa.object_key,
        "asset_kind": fa.asset_kind,
        "visibility": fa.visibility,
        "content_type": fa.content_type or "application/octet-stream",
        "size_bytes": fa.size_bytes or 0,
        "filename": filename,
        "created_at": fa.created_at.isoformat() if fa.created_at else None,
        "completed_at": fa.completed_at.isoformat() if fa.completed_at else None,
        "status": fa.status,
        "etag": fa.etag,
        "sha256": fa.sha256,
        "metadata": metadata,
    }


def _mint_share_token(*, file_id: str, user_id: str, minutes: int) -> str:
    """Create a JWT token for public file sharing."""
    now = utcnow()
    claims = {
        "typ": "file_share",
        "fid": file_id,
        "sub": user_id,
        "iat": int(now.timestamp()),
        "exp": int((now + datetime.timedelta(minutes=minutes)).timestamp()),
        "iss": SETTINGS.service_name,
        "aud": f"{SETTINGS.service_name}:file_share",
    }
    return jwt.encode(claims, SETTINGS.jwt_secret, algorithm="HS256")


# ============================================================================
# Routes
# ============================================================================

# Asset kinds that are internal/system files (excluded from user file listing by default)
INTERNAL_ASSET_KINDS = {"run_log", "sse_log"}


@router.get(
    "",
    summary="List user files",
    response_model=FilesListResponse,
)
async def list_my_files(
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    bucket: Optional[str] = Query(None, description="Filter by bucket (public, private, tmp)"),
    asset_kind: Optional[str] = Query(None, description="Filter by asset kind"),
    status: Optional[str] = Query("completed", description="Filter by status"),
    sort_by: str = Query("created_at", description="Sort field (created_at, size_bytes, filename)"),
    sort_order: str = Query("desc", description="Sort order (asc, desc)"),
    include_internal: bool = Query(False, description="Include internal files like run_log, sse_log"),
):
    """
    List all files owned by the current user.
    Only shows completed files by default.
    Excludes internal system files (run_log, sse_log) unless include_internal=true.
    """
    # Build base query
    conds = [
        FileAsset.user_id == user.id,
        FileAsset.deleted_at == None,  # Exclude soft-deleted files
    ]

    # Exclude internal asset kinds by default
    if not include_internal and not asset_kind:
        conds.append(FileAsset.asset_kind.notin_(INTERNAL_ASSET_KINDS))

    if bucket:
        conds.append(FileAsset.bucket == bucket)
    if asset_kind:
        conds.append(FileAsset.asset_kind == asset_kind)
    if status:
        conds.append(FileAsset.status == status)

    # Count total
    count_stmt = select(func.count()).select_from(FileAsset).where(*conds)
    total = (await session.execute(count_stmt)).scalar() or 0

    # Build list query with sorting
    stmt = select(FileAsset).where(*conds)

    # Sorting
    sort_col = getattr(FileAsset, sort_by, FileAsset.created_at)
    if sort_order == "desc":
        stmt = stmt.order_by(desc(sort_col))
    else:
        stmt = stmt.order_by(sort_col)

    stmt = stmt.offset(offset).limit(limit)

    files = (await session.execute(stmt)).scalars().all()

    return {
        "items": [_file_to_dict(f) for f in files],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.get(
    "/stats",
    summary="Get storage statistics",
    response_model=StorageStatsResponse,
)
async def get_storage_stats(
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
    include_internal: bool = Query(False, description="Include internal files like run_log, sse_log"),
):
    """
    Get storage usage statistics for the current user.
    Excludes internal system files (run_log, sse_log) unless include_internal=true.
    """
    # Only count completed, non-deleted files
    base_conds = [
        FileAsset.user_id == user.id,
        FileAsset.status == "completed",
        FileAsset.deleted_at == None,
    ]

    # Exclude internal asset kinds by default
    if not include_internal:
        base_conds.append(FileAsset.asset_kind.notin_(INTERNAL_ASSET_KINDS))

    # Total stats
    total_stmt = select(
        func.count(FileAsset.id).label("count"),
        func.coalesce(func.sum(FileAsset.size_bytes), 0).label("size"),
    ).where(*base_conds)

    total_result = (await session.execute(total_stmt)).first()
    total_files = total_result.count if total_result else 0
    total_size = total_result.size if total_result else 0

    # Stats by bucket
    bucket_stmt = select(
        FileAsset.bucket,
        func.count(FileAsset.id).label("count"),
        func.coalesce(func.sum(FileAsset.size_bytes), 0).label("size"),
    ).where(*base_conds).group_by(FileAsset.bucket)

    bucket_rows = (await session.execute(bucket_stmt)).all()
    by_bucket = {
        row.bucket: {"count": row.count, "size_bytes": row.size}
        for row in bucket_rows
    }

    # Stats by asset kind
    kind_stmt = select(
        FileAsset.asset_kind,
        func.count(FileAsset.id).label("count"),
        func.coalesce(func.sum(FileAsset.size_bytes), 0).label("size"),
    ).where(*base_conds).group_by(FileAsset.asset_kind)

    kind_rows = (await session.execute(kind_stmt)).all()
    by_kind = {
        row.asset_kind: {"count": row.count, "size_bytes": row.size}
        for row in kind_rows
    }

    return {
        "total_files": total_files,
        "total_size_bytes": int(total_size),
        "total_size_mb": round(int(total_size) / (1024 * 1024), 2),
        "by_bucket": by_bucket,
        "by_asset_kind": by_kind,
    }


@router.get(
    "/{file_id}",
    summary="Get file details",
    response_model=FileAssetOut,
)
async def get_file_details(
    file_id: str,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Get detailed information about a specific file.
    Only returns files owned by the current user.
    """
    stmt = select(FileAsset).where(
        FileAsset.id == file_id,
        FileAsset.user_id == user.id,
    )
    fa = (await session.execute(stmt)).scalars().first()

    if not fa:
        raise HTTPException(404, "File not found")

    return _file_to_dict(fa)


@router.post(
    "/{file_id}/share",
    summary="Generate a share link for a file",
    response_model=ShareLinkResponse,
)
async def create_share_link(
    file_id: str,
    request: Request,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
    minutes: int = Query(60, ge=1, le=10080, description="Link validity in minutes (max 7 days)"),
):
    """
    Generate a time-limited public share link for a file.
    Only the file owner can create share links.
    """
    # Verify ownership
    stmt = select(FileAsset).where(
        FileAsset.id == file_id,
        FileAsset.user_id == user.id,
    )
    fa = (await session.execute(stmt)).scalars().first()

    if not fa:
        raise HTTPException(404, "File not found")

    if fa.status != "completed":
        raise HTTPException(400, "Cannot share incomplete file")

    # Generate token
    token = _mint_share_token(
        file_id=file_id,
        user_id=user.id,
        minutes=minutes,
    )

    # Build share URL - points to the frontend download page
    public_base = os.getenv("PUBLIC_BASE", "").rstrip("/")
    if not public_base:
        public_base = str(request.base_url).rstrip("/")

    share_url = f"{public_base}/share/{token}"

    expires_at = utcnow() + datetime.timedelta(minutes=minutes)

    return {
        "share_url": share_url,
        "expires_at": expires_at.isoformat(),
        "expires_in_minutes": minutes,
    }


@router.delete(
    "/{file_id}",
    summary="Delete a file",
)
async def delete_file(
    file_id: str,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Delete a file. Only the file owner can delete their files.
    Note: This marks the file as deleted but does not immediately remove it from S3.
    """
    stmt = select(FileAsset).where(
        FileAsset.id == file_id,
        FileAsset.user_id == user.id,
    )
    fa = (await session.execute(stmt)).scalars().first()

    if not fa:
        raise HTTPException(404, "File not found")

    # Mark as deleted (soft delete using aborted status + deleted_at)
    fa.status = "aborted"
    fa.deleted_at = utcnow()

    await session.commit()

    return {"ok": True, "message": "File deleted"}


@router.get(
    "/{file_id}/download",
    summary="Get download URL for a file",
)
async def get_download_url(
    file_id: str,
    request: Request,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
    disposition: str = Query("attachment", description="Content-Disposition (attachment or inline)"),
):
    """
    Get a download URL for a file.
    Returns a presigned URL or a streaming endpoint.
    """
    stmt = select(FileAsset).where(
        FileAsset.id == file_id,
        FileAsset.user_id == user.id,
    )
    fa = (await session.execute(stmt)).scalars().first()

    if not fa:
        raise HTTPException(404, "File not found")

    if fa.status != "completed":
        raise HTTPException(400, "File not ready for download")

    # Build download URL
    metadata = getattr(fa, "metadata_json", None) or {}
    filename = metadata.get("filename") or fa.object_key.rsplit("/", 1)[-1]

    # Use our own stream endpoint (JWT authenticated)
    download_url = str(
        request.url_for("stream_my_file_content", file_id=fa.id).include_query_params(
            disposition=disposition,
            filename=filename,
        )
    )

    return {
        "download_url": download_url,
        "filename": filename,
        "content_type": fa.content_type,
        "size_bytes": fa.size_bytes,
    }


@router.get(
    "/{file_id}/content",
    summary="Stream file content (JWT auth)",
    name="stream_my_file_content",
)
async def stream_my_file_content(
    file_id: str,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
    disposition: str = Query("attachment", description="Content-Disposition (attachment or inline)"),
    filename: Optional[str] = Query(None, description="Override filename"),
):
    """
    Stream file content directly. Requires JWT authentication.
    """
    stmt = select(FileAsset).where(
        FileAsset.id == file_id,
        FileAsset.user_id == user.id,
    )
    fa = (await session.execute(stmt)).scalars().first()

    if not fa:
        raise HTTPException(404, "File not found")

    if fa.status != "completed":
        raise HTTPException(400, "File not ready for download")

    # Stream file from S3
    if _s3_client is None:
        raise HTTPException(500, "S3 client not available")

    s3 = _s3_client("internal")

    try:
        obj = s3.get_object(Bucket=fa.bucket, Key=fa.object_key)
    except Exception:
        raise HTTPException(404, "File not found in storage")

    body = obj["Body"]
    media_type = fa.content_type or "application/octet-stream"

    metadata = getattr(fa, "metadata_json", None) or {}
    final_filename = filename or metadata.get("filename") or fa.object_key.rsplit("/", 1)[-1]

    headers = {
        "Content-Disposition": f'{disposition}; filename="{final_filename}"',
        "Cache-Control": "private, max-age=3600",
    }
    if obj.get("ContentLength") is not None:
        headers["Content-Length"] = str(obj["ContentLength"])

    return StreamingResponse(body, media_type=media_type, headers=headers)


# ============================================================================
# Share link download route (public, no auth required)
# ============================================================================

@router.get(
    "/share/{token}/content",
    summary="Download a shared file (public)",
    include_in_schema=False,
)
async def download_shared_file(
    token: str,
    session: AsyncSession = Depends(get_session),
    disposition: str = Query("attachment", description="Content-Disposition"),
):
    """
    Download a file using a share token.
    This endpoint is public and does not require authentication.
    """
    # Decode and verify token
    try:
        claims = jwt.decode(
            token,
            SETTINGS.jwt_secret,
            algorithms=["HS256"],
            audience=f"{SETTINGS.service_name}:file_share",
        )
        file_id = claims.get("fid")
        if not file_id:
            raise ValueError("Missing file_id in token")
    except Exception:
        raise HTTPException(401, "Invalid or expired share link")

    # Get file
    stmt = select(FileAsset).where(FileAsset.id == file_id)
    fa = (await session.execute(stmt)).scalars().first()

    if not fa or fa.status != "completed":
        raise HTTPException(404, "File not found or not available")

    # Stream file from S3
    if _s3_client is None:
        raise HTTPException(500, "S3 client not available")

    s3 = _s3_client("internal")

    try:
        obj = s3.get_object(Bucket=fa.bucket, Key=fa.object_key)
    except Exception:
        raise HTTPException(404, "File not found in storage")

    body = obj["Body"]
    media_type = fa.content_type or "application/octet-stream"

    metadata = getattr(fa, "metadata_json", None) or {}
    filename = metadata.get("filename") or fa.object_key.rsplit("/", 1)[-1]

    headers = {
        "Content-Disposition": f'{disposition}; filename="{filename}"',
    }
    if obj.get("ContentLength") is not None:
        headers["Content-Length"] = str(obj["ContentLength"])

    return StreamingResponse(body, media_type=media_type, headers=headers)


@router.get(
    "/share/{token}/info",
    summary="Get shared file info (public)",
    include_in_schema=False,
)
async def get_shared_file_info(
    token: str,
    session: AsyncSession = Depends(get_session),
):
    """
    Get file metadata using a share token.
    This endpoint is public and does not require authentication.
    Used by the download page to display file info before download.
    """
    # Decode and verify token
    try:
        claims = jwt.decode(
            token,
            SETTINGS.jwt_secret,
            algorithms=["HS256"],
            audience=f"{SETTINGS.service_name}:file_share",
        )
        file_id = claims.get("fid")
        exp = claims.get("exp")
        if not file_id:
            raise ValueError("Missing file_id in token")
    except jwt.ExpiredSignatureError:
        raise HTTPException(410, "Share link has expired")
    except Exception:
        raise HTTPException(401, "Invalid share link")

    # Get file
    stmt = select(FileAsset).where(FileAsset.id == file_id)
    fa = (await session.execute(stmt)).scalars().first()

    if not fa or fa.status != "completed":
        raise HTTPException(404, "File not found or not available")

    metadata = getattr(fa, "metadata_json", None) or {}
    filename = metadata.get("filename") or fa.object_key.rsplit("/", 1)[-1]

    # Check if file is previewable
    content_type = fa.content_type or "application/octet-stream"
    is_image = content_type.startswith("image/")
    is_pdf = content_type == "application/pdf"
    is_text = content_type.startswith("text/") or content_type in [
        "application/json",
        "application/javascript",
        "application/xml",
    ]
    is_video = content_type.startswith("video/")
    is_audio = content_type.startswith("audio/")

    return {
        "filename": filename,
        "content_type": content_type,
        "size_bytes": fa.size_bytes,
        "created_at": fa.created_at.isoformat() if fa.created_at else None,
        "expires_at": datetime.datetime.fromtimestamp(exp, tz=datetime.timezone.utc).isoformat() if exp else None,
        "preview": {
            "is_image": is_image,
            "is_pdf": is_pdf,
            "is_text": is_text,
            "is_video": is_video,
            "is_audio": is_audio,
            "can_preview": is_image or is_pdf or is_video or is_audio,
        },
    }
