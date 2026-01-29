# services/admin/storage.py
from __future__ import annotations
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, FileAsset, UploadSession, utcnow

router = APIRouter()


@router.get("/storage")
async def storage(session: AsyncSession = Depends(get_session)) -> Dict[str, Any]:
    by_bucket = (
        await session.execute(
            select(
                FileAsset.bucket,
                func.count(FileAsset.id),
                func.coalesce(func.sum(FileAsset.size_bytes), 0),
            ).group_by(FileAsset.bucket)
        )
    ).all()

    largest = (
        await session.execute(
            select(
                FileAsset.id,
                FileAsset.bucket,
                FileAsset.object_key,
                FileAsset.size_bytes,
                FileAsset.created_at,
            )
            .order_by(desc(FileAsset.size_bytes))
            .limit(50)
        )
    ).all()

    stale_uploads = (
        await session.execute(
            select(
                UploadSession.id,
                UploadSession.object_key,
                UploadSession.status,
                UploadSession.expires_at,
            )
            .where(
                UploadSession.status != "completed",
                UploadSession.expires_at < utcnow(),
            )
            .order_by(desc(UploadSession.expires_at))
            .limit(50)
        )
    ).all()

    return {
        "by_bucket": [
            {"bucket": b, "count": int(c or 0), "bytes": int(sz or 0)}
            for (b, c, sz) in by_bucket
        ],
        "largest": [
            {
                "id": i,
                "bucket": b,
                "key": k,
                "bytes": int(sz or 0),
                "created_at": ca.isoformat() if ca else None,
            }
            for (i, b, k, sz, ca) in largest
        ],
        "stale_uploads": [
            {
                "id": i,
                "key": k,
                "status": s,
                "expires_at": ea.isoformat() if ea else None,
            }
            for (i, k, s, ea) in stale_uploads
        ],
    }
