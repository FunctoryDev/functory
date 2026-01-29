# apis/s3_api.py
from __future__ import annotations

import os
import uuid
import datetime
from typing import Optional, List, Tuple, Dict, Literal
from urllib.parse import urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, EndpointConnectionError

from fastapi import APIRouter, Depends, HTTPException, Query, Body, Request, Response
from fastapi.responses import RedirectResponse, StreamingResponse
import tempfile
from starlette.datastructures import URL
from pydantic import BaseModel, Field, field_validator, conint
import anyio

from sqlalchemy import (
    select, text, String, Integer, DateTime,
    JSON as SA_JSON, ForeignKey, UniqueConstraint, CheckConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.mutable import MutableDict

from jose import jwt, JWTError

from core import (
    Base, utcnow, SETTINGS,
    get_session, dep_api_key, ApiKey, FileAsset, UploadSession
)

# =============================================================================
# MODELS
# =============================================================================



# =============================================================================
# S3 HELPERS
# =============================================================================

# Buckets (noms figés par défaut ; surcharge possible via env)
BUCKET_PUBLIC = os.getenv("BUCKET_PUBLIC", "public")
BUCKET_PRIVATE = os.getenv("BUCKET_PRIVATE", "private")
BUCKET_TMP = os.getenv("BUCKET_TMP", "tmp")

PUBLIC_KINDS = {"profile_image", "function_image", "social_media"}
PRIVATE_KINDS = {"user_upload", "job_input", "job_output", "doc"}

def _api_base(request: Request) -> str:
    """
    Base absolue de l'API pour fabriquer des URLs complètes.
    Priorité à PUBLIC_BASE si présent (ex: https://api.functory.dev),
    sinon on dérive de request.base_url (protégé derrière un LB/reverse-proxy).
    """
    public_base = (os.getenv("PUBLIC_BASE") or "").strip().rstrip("/")
    if public_base:
        return public_base
    # request.base_url est de type URL (se termine par '/')
    return str(request.base_url).rstrip("/")

def _iter_s3_body(body, chunk_size: int = 1024 * 1024):
    """Générateur qui stream le body S3 vers la réponse HTTP."""
    try:
        while True:
            chunk = body.read(chunk_size)
            if not chunk:
                break
            yield chunk
    finally:
        try:
            body.close()
        except Exception:
            pass

def _s3_client(purpose: str = "internal"):
    """
    purpose:
      - "internal": appels serveur (create_multipart_upload, complete, head, etc.) vers MinIO en LAN.
      - "public"  : génération d'URL présignées pointant vers le reverse proxy Traefik.
    """
    internal_ep = os.getenv("MINIO_INTERNAL_ENDPOINT", os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000"))
    public_ep   = os.getenv("MINIO_PUBLIC_ENDPOINT", "").strip() or internal_ep
    endpoint    = internal_ep if purpose != "public" else public_ep

    # Choix SSL en fonction du schéma de l'endpoint (privilégier l’URL elle-même).
    is_https = endpoint.lower().startswith("https://")
    verify_tls = (os.getenv("S3_VERIFY", "true").lower() in ("1","true","yes","on")) if is_https else False

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
        aws_secret_access_key=os.getenv("MINIO_SECRET_KEY", "minioadmin"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
        use_ssl=is_https,
        config=Config(
            s3={"addressing_style": os.getenv("S3_ADDRESSING_STYLE", "path")},
            retries={"max_attempts": 5, "mode": "standard"},
            connect_timeout=10, read_timeout=300,
        ),
        verify=verify_tls,
    )

def _ensure_bucket(s3, bucket: str) -> None:
    try:
        s3.head_bucket(Bucket=bucket)
    except ClientError as e:
        code = str(e.response.get("Error", {}).get("Code") or "")
        if code in ("404", "NoSuchBucket", "NotFound"):
            s3.create_bucket(Bucket=bucket)
        else:
            raise

def _tenant_user_or_400(key: ApiKey) -> tuple[str, str]:
    if not key.user_id:
        raise HTTPException(400, "Cette clé API n'est pas rattachée à un utilisateur.")
    return key.tenant_id, key.user_id

def _choose_bucket_and_visibility(asset_kind: str, target_bucket: Optional[str]) -> Tuple[str, str]:
    """
    - Par défaut, on envoie tout dans BUCKET_TMP avec visibility='private' (upload staging).
    - Si target_bucket fourni ('public'/'private'), on force ce choix (avec visibility adaptée).
    """
    if target_bucket:
        if target_bucket not in {BUCKET_PUBLIC, BUCKET_PRIVATE, BUCKET_TMP}:
            raise HTTPException(400, f"target_bucket invalide (attendu: {BUCKET_PUBLIC}|{BUCKET_PRIVATE}|{BUCKET_TMP})")
        if target_bucket == BUCKET_PUBLIC:
            return BUCKET_PUBLIC, "public"
        if target_bucket == BUCKET_PRIVATE:
            # pour des datasets/artefacts, on peut élargir à 'tenant' si besoin
            vis = "tenant" if asset_kind in PRIVATE_KINDS else "private"
            return BUCKET_PRIVATE, vis
        return BUCKET_TMP, "private"

    # défaut = TMP
    return BUCKET_TMP, "private"

def _build_object_key(*, tenant_id: str, owner_id: str, asset_kind: str, filename: str) -> str:
    """
    Clé S3 standardisée (sans scope redondant):
    {tenant}/{asset_kind}/{YYYY}/{MM}/{owner_id}/{uuid}/{basename}
    """
    base = (os.path.basename(filename) or "file.bin")[:180]
    now = datetime.datetime.now(tz=datetime.timezone.utc)
    y = now.strftime("%Y")
    m = now.strftime("%m")
    return f"{tenant_id}/{asset_kind}/{y}/{m}/{owner_id}/{uuid.uuid4().hex}/{base}"

# =============================================================================
# SCHEMAS
# =============================================================================

class CreateSessionIn(BaseModel):
    filename: str = Field(..., description="Nom d'origine (pour Content-Disposition)")
    content_type: Optional[str] = "application/octet-stream"
    size_hint: Optional[int] = Field(None, description="Taille approximative (octets) pour validation/UX")

    # Nouveaux champs
    asset_kind: str = Field(
        "user_upload",
        description="Type d'asset: user_upload | profile_image | function_image | social_media | job_input | job_output | doc | ...",
    )
    owner_id: Optional[str] = Field(
        None,
        description="Identifiant logique de l'objet parent (par défaut: user_id; ex: function_id pour function_image).",
    )
    parent_id: Optional[str] = Field(None, description="Optionnel: variante rattachée à un master (file_assets.id).")

    # Bucket de staging/cible (optionnel) — par défaut on met en TMP
    target_bucket: Optional[str] = Field(
        None, description="Force le bucket de destination: 'public' | 'private' | 'tmp' (défaut: tmp)."
    )

    @field_validator("target_bucket")
    @classmethod
    def _validate_target_bucket(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        allowed = {BUCKET_PUBLIC, BUCKET_PRIVATE, BUCKET_TMP}
        if v not in allowed:
            raise ValueError(f"target_bucket doit être dans {allowed}")
        return v


class CreateSessionOut(BaseModel):
    session_id: str
    file_id: str
    bucket: str
    object_key: str
    upload_id: str
    asset_kind: str
    visibility: str
    part_min_mb: int = 5
    part_max_mb: int = 256

class SignPartOut(BaseModel):
    url: str
    expires_in: int = 900

class PartRef(BaseModel):
    ETag: str
    PartNumber: int

class CompleteOut(BaseModel):
    ok: bool = True
    location: Optional[str] = None
    etag: Optional[str] = None
    size_bytes: Optional[int] = None

# =============================================================================
# ROUTERS
# =============================================================================

router = APIRouter(prefix="/files", tags=["files"])
public_router = APIRouter(tags=["files"])  # pour /dl/{token} sans préfixe

# ---------------- Multipart Upload (Option A) ----------------
def _get_s3_client_mpu(*, purpose: str = "internal"):
    """
    Client S3 pour init MPU + presign.
    purpose="internal" → appels LAN (create_multipart_upload)
    purpose="public"   → presign URLs consommables depuis Internet (Modal)
    """
    internal_ep = os.getenv("MINIO_INTERNAL_ENDPOINT", os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000"))
    public_ep   = (os.getenv("MINIO_PUBLIC_ENDPOINT") or "").strip() or internal_ep
    endpoint    = public_ep if purpose == "public" else internal_ep
    is_https    = endpoint.lower().startswith("https://")
    verify_tls  = (os.getenv("S3_VERIFY", "true").lower() in ("1","true","yes","on")) if is_https else False
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
        aws_secret_access_key=os.getenv("MINIO_SECRET_KEY", "minioadmin"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
        use_ssl=is_https,
        verify=verify_tls,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": os.getenv("S3_ADDRESSING_STYLE", "path")},
            retries={"max_attempts": 5, "mode": "standard"},
            connect_timeout=10, read_timeout=60,
        ),
    )

class MultipartInitRequest(BaseModel):
    bucket_class: Literal["public", "private", "tmp"]
    object_key: str
    num_parts: conint(ge=1, le=10000) = 20
    content_type: Optional[str] = None
    expires_seconds: conint(ge=60, le=604800) = 3600  # max 7 jours

@router.post("/multipart/init")
def s3_multipart_init(payload: MultipartInitRequest, key: ApiKey = Depends(dep_api_key)):
    """
    Retourne: { bucket, key, upload_id, parts: [{part_number, url}] }
    L'exécuteur PUT chaque part sur `url`, collecte les ETag, puis renvoie
    { multipart_upload: { upload_id, parts: [{PartNumber, ETag}, ...] } } dans son résultat.
    """
    # 1) Créer l'upload via l'endpoint interne (évite les blocages réseau)
    s3_int = _get_s3_client_mpu(purpose="internal")
    kwargs = {"Bucket": payload.bucket_class, "Key": payload.object_key}
    if payload.content_type:
        kwargs["ContentType"] = payload.content_type
    try:
        mpu = s3_int.create_multipart_upload(**kwargs)
    except Exception as e:
        # Répondre vite et clairement si MinIO est injoignable
        raise HTTPException(status_code=502, detail=f"create_multipart_upload failed: {e}")
    upload_id = mpu["UploadId"]

    # 2) Générer des URLs présignées sur l'endpoint PUBLIC (utilisables depuis Modal)
    s3_pub = _get_s3_client_mpu(purpose="public")
    parts = []
    for pn in range(1, int(payload.num_parts) + 1):
        url = s3_pub.generate_presigned_url(
            ClientMethod="upload_part",
            Params={
                "Bucket": payload.bucket_class,
                "Key": payload.object_key,
                "UploadId": upload_id,
                "PartNumber": pn,
            },
            ExpiresIn=int(payload.expires_seconds),
        )
        parts.append({"part_number": pn, "url": url})
    return {
        "bucket": payload.bucket_class,
        "key": payload.object_key,
        "upload_id": upload_id,
        "parts": parts,
        "expires_seconds": int(payload.expires_seconds),
    }

async def complete_multipart_from_manifest(bucket: str, key: str, upload_id: str, parts: List[Dict]):
    """
    parts: [{"PartNumber": int, "ETag": str}, ...] triés par PartNumber.
    """
    s3 = _get_s3_client_mpu()
    await anyio.to_thread.run_sync(
        lambda: s3.complete_multipart_upload(
            Bucket=bucket,
            Key=key,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts},
        )
    )

# ---- 1) Créer une session + create_multipart_upload --------------------------

@router.post("/sessions", response_model=CreateSessionOut)
async def create_upload_session(
    payload: CreateSessionIn,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, user_id = _tenant_user_or_400(key)

    bucket, visibility = _choose_bucket_and_visibility(payload.asset_kind, payload.target_bucket)
    owner_id = payload.owner_id or user_id
    object_key = _build_object_key(
        tenant_id=tenant_id,
        owner_id=owner_id,
        asset_kind=payload.asset_kind,
        filename=payload.filename,
    )

    s3 = _s3_client()
    try:
        _ensure_bucket(s3, bucket)
        resp = s3.create_multipart_upload(
            Bucket=bucket,
            Key=object_key,
            ContentType=payload.content_type or "application/octet-stream",
        )
        upload_id = resp["UploadId"]
    except EndpointConnectionError as e:
        raise HTTPException(503, f"MinIO injoignable: {e}")
    except ClientError as e:
        raise HTTPException(502, f"S3 error: {e.response.get('Error', {})}")

    # Persiste FileAsset + UploadSession
    fa = FileAsset(
        tenant_id=tenant_id,
        user_id=user_id,
        bucket=bucket,
        object_key=object_key,
        asset_kind=payload.asset_kind,
        visibility=visibility,
        parent_id=payload.parent_id,
        content_type=payload.content_type or "application/octet-stream",
        status="open",
        metadata_json={"filename": payload.filename, "owner_id": owner_id},
    )
    session.add(fa)
    await session.flush()

    us = UploadSession(
        tenant_id=tenant_id,
        user_id=user_id,
        file_id=fa.id,
        bucket=bucket,
        object_key=object_key,
        upload_id=upload_id,
        size_hint=payload.size_hint,
        expires_at=utcnow() + datetime.timedelta(minutes=30),
        status="open",
    )
    session.add(us)
    await session.commit()

    return CreateSessionOut(
        session_id=us.id,
        file_id=fa.id,
        bucket=bucket,
        object_key=object_key,
        upload_id=upload_id,
        asset_kind=payload.asset_kind,
        visibility=visibility,
    )

# ---- 2) Présigner une part ---------------------------------------------------

@router.post("/sessions/{session_id}/sign-part", response_model=SignPartOut)
async def sign_part(
    session_id: str,
    part_number: int = Query(..., ge=1),
    request: Request = None,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, user_id = _tenant_user_or_400(key)
    us = (await session.execute(
        select(UploadSession).where(UploadSession.id == session_id)
    )).scalars().first()
    if not us or us.tenant_id != tenant_id or us.user_id != user_id:
        raise HTTPException(404, "Session introuvable")
    if us.status != "open":
        raise HTTPException(409, f"Session status={us.status}")

    # URL absolue vers l’endpoint "ouvert" (auth par token) + token court
    base = _api_base(request)
    tok = _mint_upload_token(session_id=session_id, user_id=user_id, part_number=int(part_number), minutes=15)
    abs_url = f"{base}/files/sessions/{session_id}/upload-part-open?partNumber={int(part_number)}&tok={tok}"
    return SignPartOut(url=abs_url)

# ---- 3) (optionnel) Lister les parts déjà reçues -----------------------------

@router.get("/sessions/{session_id}/parts")
async def list_parts(
    session_id: str,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, user_id = _tenant_user_or_400(key)
    us = (await session.execute(
        select(UploadSession).where(UploadSession.id == session_id)
    )).scalars().first()
    if not us or us.tenant_id != tenant_id or us.user_id != user_id:
        raise HTTPException(404, "Session introuvable")
    s3 = _s3_client()
    try:
        resp = s3.list_parts(Bucket=us.bucket, Key=us.object_key, UploadId=us.upload_id)
        parts = [
            {"PartNumber": p["PartNumber"], "ETag": p["ETag"].strip('"'), "Size": p["Size"]}
            for p in resp.get("Parts", [])
        ]
        return {"parts": parts}
    except ClientError as e:
        raise HTTPException(502, f"S3 list_parts error: {e.response.get('Error', {})}")

# ---- 4) Compléter l'upload ---------------------------------------------------

@router.post("/sessions/{session_id}/complete", response_model=CompleteOut)
async def complete_upload(
    session_id: str,
    parts: List[PartRef] = Body(..., embed=True),  # {"parts":[{ETag,PartNumber},...]}
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, user_id = _tenant_user_or_400(key)
    us = (await session.execute(
        select(UploadSession).where(UploadSession.id == session_id)
    )).scalars().first()
    if not us or us.tenant_id != tenant_id or us.user_id != user_id:
        raise HTTPException(404, "Session introuvable")
    if us.status != "open":
        raise HTTPException(409, f"Session status={us.status}")

    s3 = _s3_client()
    parts_sorted = sorted([p.model_dump() for p in parts], key=lambda x: x["PartNumber"])
    try:
        comp = s3.complete_multipart_upload(
            Bucket=us.bucket,
            Key=us.object_key,
            UploadId=us.upload_id,
            MultipartUpload={"Parts": parts_sorted},
        )
    except ClientError as e:
        raise HTTPException(502, f"S3 complete error: {e.response.get('Error', {})}")

    # MAJ DB
    fa = (await session.execute(
        select(FileAsset).where(FileAsset.id == us.file_id)
    )).scalars().first()
    if fa:
        fa.status = "completed"
        fa.completed_at = utcnow()
        try:
            head = s3.head_object(Bucket=fa.bucket, Key=fa.object_key)
            fa.size_bytes = int(head.get("ContentLength") or 0)
            fa.etag = (head.get("ETag") or "").strip('"') or fa.etag
        except Exception:
            fa.etag = (comp.get("ETag") or "").strip('"') or fa.etag
    us.status = "completed"
    await session.commit()

    return CompleteOut(
        ok=True,
        location=comp.get("Location"),
        etag=getattr(fa, "etag", None),
        size_bytes=getattr(fa, "size_bytes", None),
    )

# ---- 5) Abandonner la session ------------------------------------------------

@router.post("/sessions/{session_id}/abort")
async def abort_upload(
    session_id: str,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, user_id = _tenant_user_or_400(key)
    us = (await session.execute(
        select(UploadSession).where(UploadSession.id == session_id)
    )).scalars().first()
    if not us or us.tenant_id != tenant_id or us.user_id != user_id:
        raise HTTPException(404, "Session introuvable")

    s3 = _s3_client()
    try:
        if us.upload_id:
            s3.abort_multipart_upload(Bucket=us.bucket, Key=us.object_key, UploadId=us.upload_id)
    except ClientError:
        pass

    us.status = "aborted"
    fa = (await session.execute(select(FileAsset).where(FileAsset.id == us.file_id))).scalars().first()
    if fa:
        fa.status = "aborted"
    await session.commit()
    return {"aborted": True}

# ---- 6) Download (auth propriétaire) ----------------------------------------

@router.get("/{file_id}/download")
async def download_file(
    file_id: str,
    disposition: Optional[str] = Query("attachment", pattern="^(attachment|inline)$"),
    request: Request = None,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, _user_id = _tenant_user_or_400(key)
    fa = (await session.execute(
        select(FileAsset).where(FileAsset.id == file_id)
    )).scalars().first()
    if not fa or fa.tenant_id != tenant_id:
        raise HTTPException(404, "Fichier introuvable")
    if fa.status != "completed":
        raise HTTPException(409, "Fichier pas encore disponible")

    filename = (fa.metadata_json or {}).get("filename") or os.path.basename(fa.object_key) or "file.bin"
    abs_url = request.url_for("stream_file_content", file_id=file_id)
    abs_url = str(URL(str(abs_url)).include_query_params(
        disposition=disposition,
        filename=filename,
    ))
    return {"url": abs_url}

@router.get("/{file_id}/content")
async def stream_file_content(
    file_id: str,
    disposition: Optional[str] = Query("attachment", pattern="^(attachment|inline)$"),
    filename: Optional[str] = Query(None),
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    tenant_id, _user_id = _tenant_user_or_400(key)
    fa = (await session.execute(
        select(FileAsset).where(FileAsset.id == file_id)
    )).scalars().first()
    if not fa or fa.tenant_id != tenant_id:
        raise HTTPException(404, "Fichier introuvable")
    if fa.status != "completed":
        raise HTTPException(409, "Fichier pas encore disponible")

    s3 = _s3_client("internal")
    range_header = request.headers.get("Range")
    params = {"Bucket": fa.bucket, "Key": fa.object_key}
    if range_header:
        params["Range"] = range_header
    try:
        obj = s3.get_object(**params)
    except ClientError as e:
        raise HTTPException(502, f"S3 get_object error: {e.response.get('Error', {})}")

    body = obj["Body"]
    status = 206 if "ContentRange" in obj else 200
    headers = {
        "Accept-Ranges": "bytes",
        "ETag": (obj.get("ETag") or "").strip('"'),
    }
    if obj.get("ContentLength") is not None:
        headers["Content-Length"] = str(obj["ContentLength"])
    if obj.get("ContentRange"):
        headers["Content-Range"] = obj["ContentRange"]
    # Type & nom
    media_type = fa.content_type or obj.get("ContentType") or "application/octet-stream"
    _filename = filename or (fa.metadata_json or {}).get("filename") or os.path.basename(fa.object_key) or "file.bin"
    headers["Content-Disposition"] = f'{disposition}; filename="{_filename}"'

    return StreamingResponse(_iter_s3_body(body), status_code=status, media_type=media_type, headers=headers)

# ---- 7) Lien public time-boxed ----------------------------------------------

def _mint_download_token(*, file_id: str, user_id: str, minutes: int = 60) -> str:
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

def _mint_upload_token(*, session_id: str, user_id: str, part_number: int, minutes: int = 15) -> str:
    now = utcnow()
    claims = {
        "typ": "upload_part",
        "sid": session_id,
        "sub": user_id,
        "pn": int(part_number),
        "iat": int(now.timestamp()),
        "exp": int((now + datetime.timedelta(minutes=minutes)).timestamp()),
        "iss": SETTINGS.service_name,
        "aud": f"{SETTINGS.service_name}:upload",
    }
    return jwt.encode(claims, SETTINGS.jwt_secret, algorithm="HS256")

@router.post("/{file_id}/share")
async def create_share_link(
    file_id: str,
    minutes: int = Query(60, ge=1, le=7*24*60),
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, user_id = _tenant_user_or_400(key)
    fa = (await session.execute(
        select(FileAsset).where(FileAsset.id == file_id)
    )).scalars().first()
    if not fa or fa.tenant_id != tenant_id or fa.status != "completed":
        raise HTTPException(404, "Fichier indisponible")

    tok = _mint_download_token(file_id=file_id, user_id=user_id, minutes=minutes)
    base = os.getenv("PUBLIC_BASE", "").rstrip("/") or ""
    link = (f"{base}/dl/{tok}") if base else f"/dl/{tok}"
    return {"link": link, "expires_minutes": minutes}

# Endpoint public de téléchargement (redirige vers URL présignée)
@public_router.get("/dl/{token}", include_in_schema=False)
async def public_download(token: str, request: Request, session: AsyncSession = Depends(get_session)):
    try:
        claims = jwt.decode(
            token,
            SETTINGS.jwt_secret,
            algorithms=["HS256"],
            audience=f"{SETTINGS.service_name}:download",
            issuer=SETTINGS.service_name,
        )
    except JWTError as e:
        raise HTTPException(401, f"Invalid token: {e}")

    file_id = claims.get("fid")
    if not file_id:
        raise HTTPException(400, "Bad token")

    fa = (await session.execute(
        select(FileAsset).where(FileAsset.id == file_id)
    )).scalars().first()
    if not fa or fa.status != "completed":
        raise HTTPException(404, "File not available")

    s3 = _s3_client("internal")
    range_header = request.headers.get("Range")
    params = {"Bucket": fa.bucket, "Key": fa.object_key}
    if range_header:
        params["Range"] = range_header
    try:
        obj = s3.get_object(**params)
    except ClientError as e:
        raise HTTPException(502, f"S3 get_object error: {e.response.get('Error', {})}")

    body = obj["Body"]
    status = 206 if "ContentRange" in obj else 200
    headers = {
        "Accept-Ranges": "bytes",
        "ETag": (obj.get("ETag") or "").strip('"'),
        "Cache-Control": "private, max-age=0, must-revalidate",
    }
    if obj.get("ContentLength") is not None:
        headers["Content-Length"] = str(obj["ContentLength"])
    if obj.get("ContentRange"):
        headers["Content-Range"] = obj["ContentRange"]

    media_type = (fa.content_type or obj.get("ContentType") or "application/octet-stream")
    filename = (fa.metadata_json or {}).get("filename") or os.path.basename(fa.object_key) or "file.bin"
    headers["Content-Disposition"] = f'attachment; filename="{filename}"'

    # Redirige (307) vers un endpoint public qui streame le contenu avec le même token
    content_url = request.url_for("public_stream_with_token", token=token)
    return RedirectResponse(str(content_url), status_code=307)


@router.put("/sessions/{session_id}/upload-part", name="files_upload_part")
async def upload_part_proxy(
    session_id: str,
    partNumber: int = Query(..., ge=1),
    request: Request = None,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    tenant_id, user_id = _tenant_user_or_400(key)
    us = (await session.execute(
        select(UploadSession).where(UploadSession.id == session_id)
    )).scalars().first()
    if not us or us.tenant_id != tenant_id or us.user_id != user_id:
        raise HTTPException(404, "Session introuvable")
    if us.status != "open":
        raise HTTPException(409, f"Session status={us.status}")

    # On écrit le flux entrant dans un fichier temporaire pour éviter de charger en RAM.
    # (Les parts font typiquement 5–64 Mo ; ça reste O(1) mémoire côté process.)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp_path = tmp.name
            async for chunk in request.stream():
                tmp.write(chunk)
            tmp.flush()
            tmp.seek(0)

        s3 = _s3_client("internal")
        with open(tmp_path, "rb") as fh:
            # Optionnel: si le client envoie Content-MD5, on le propage à S3 pour vérifier l’intégrité
            content_md5 = request.headers.get("Content-MD5")
            kwargs = dict(
                Bucket=us.bucket,
                Key=us.object_key,
                UploadId=us.upload_id,
                PartNumber=int(partNumber),
                Body=fh,
            )
            if content_md5:
                kwargs["ContentMD5"] = content_md5
            resp = s3.upload_part(**kwargs)
        etag = (resp.get("ETag") or "").strip('"')
        if not etag:
            raise HTTPException(502, "Upload part: ETag manquant")
        # Comportement type S3 : ETag renvoyé dans les HEADERS, pas en JSON
        # (ton script lit up.headers["ETag"])
        return Response(
            status_code=200,
            headers={
                "ETag": f'"{etag}"',             # avec guillemets comme S3
                "x-part-number": str(int(partNumber)),
                "Content-Length": "0",
            },
        )
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@public_router.api_route(
    "/dl/{token}/content",
    methods=["GET", "HEAD"],
    name="public_stream_with_token",
    include_in_schema=False,
)
async def public_stream_with_token(
    token: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    disposition: str = Query("attachment", pattern="^(attachment|inline)$"),
    filename: Optional[str] = Query(None),
):
    # 1) Vérif & décodage du token
    try:
        claims = jwt.decode(
            token,
            SETTINGS.jwt_secret,
            algorithms=["HS256"],
            audience=f"{SETTINGS.service_name}:download",
            issuer=SETTINGS.service_name,
        )
    except JWTError as e:
        raise HTTPException(401, f"Invalid token: {e}")

    file_id = claims.get("fid")
    if not file_id:
        raise HTTPException(400, "Bad token")

    # 2) Récupère le FileAsset et vérifie l’état
    fa = (await session.execute(
        select(FileAsset).where(FileAsset.id == file_id)
    )).scalars().first()
    if not fa or fa.status != "completed":
        raise HTTPException(404, "File not available")

    # 3) Fetch S3 (MinIO) avec support du Range
    s3 = _s3_client("internal")
    range_header = request.headers.get("Range")
    params = {"Bucket": fa.bucket, "Key": fa.object_key}
    if range_header:
        params["Range"] = range_header

    try:
        obj = s3.get_object(**params)
    except ClientError as e:
        raise HTTPException(502, f"S3 get_object error: {e.response.get('Error', {})}")

    # 4) Prépare la réponse streaming
    body = obj["Body"]
    status = 206 if "ContentRange" in obj else 200
    headers = {
        "Accept-Ranges": "bytes",
        "ETag": (obj.get("ETag") or "").strip('"'),
        "Cache-Control": "private, max-age=0, must-revalidate",
    }
    if obj.get("ContentLength") is not None:
        headers["Content-Length"] = str(obj["ContentLength"])
    if obj.get("ContentRange"):
        headers["Content-Range"] = obj["ContentRange"]

    media_type = fa.content_type or obj.get("ContentType") or "application/octet-stream"
    _filename = (
        filename
        or (fa.metadata_json or {}).get("filename")
        or os.path.basename(fa.object_key)
        or "file.bin"
    )
    headers["Content-Disposition"] = f'{disposition}; filename="{_filename}"'

    return StreamingResponse(_iter_s3_body(body), status_code=status, media_type=media_type, headers=headers)


@router.put("/sessions/{session_id}/upload-part-open")
async def upload_part_proxy_open(
    session_id: str,
    partNumber: int = Query(..., ge=1),
    tok: str = Query(..., description="JWT court émis par /sign-part"),
    request: Request = None,
    session: AsyncSession = Depends(get_session),
):
    # 1) Valide le token
    try:
        claims = jwt.decode(
            tok,
            SETTINGS.jwt_secret,
            algorithms=["HS256"],
            audience=f"{SETTINGS.service_name}:upload",
            issuer=SETTINGS.service_name,
        )
    except JWTError as e:
        raise HTTPException(401, f"Invalid token: {e}")

    if claims.get("typ") != "upload_part":
        raise HTTPException(400, "Bad token type")
    if claims.get("sid") != session_id:
        raise HTTPException(400, "Token mismatch (session)")
    if int(claims.get("pn", -1)) != int(partNumber):
        raise HTTPException(400, "Token mismatch (partNumber)")
    token_user_id = claims.get("sub")

    # 2) Charge la session et vérifie l’état + propriétaire
    us = (await session.execute(
        select(UploadSession).where(UploadSession.id == session_id)
    )).scalars().first()
    if not us:
        raise HTTPException(404, "Session introuvable")
    if us.status != "open":
        raise HTTPException(409, f"Session status={us.status}")
    if token_user_id and us.user_id != token_user_id:
        raise HTTPException(403, "Token user mismatch")

    # 3) Buffer disque (O(1) RAM) puis upload_part S3
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp_path = tmp.name
            async for chunk in request.stream():
                tmp.write(chunk)
            tmp.flush()
            tmp.seek(0)

        s3 = _s3_client("internal")
        with open(tmp_path, "rb") as fh:
            content_md5 = request.headers.get("Content-MD5")
            kwargs = dict(
                Bucket=us.bucket,
                Key=us.object_key,
                UploadId=us.upload_id,
                PartNumber=int(partNumber),
                Body=fh,
            )
            if content_md5:
                kwargs["ContentMD5"] = content_md5
            resp = s3.upload_part(**kwargs)

        etag = (resp.get("ETag") or "").strip('"')
        if not etag:
            raise HTTPException(502, "Upload part: ETag manquant")

        # Réponse type S3 (ETag en header)
        return Response(
            status_code=200,
            headers={
                "ETag": f'"{etag}"',
                "x-part-number": str(int(partNumber)),
                "Content-Length": "0",
            },
        )
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

# --- NEW: lecture publique directe par file_id (si visibility='public') -----
@public_router.get("/files/{file_id}", include_in_schema=False)
async def public_read_file_by_id(
    file_id: str,
    request: Request,
    disposition: str = Query("inline", pattern="^(attachment|inline)$"),
    filename: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_session),
):
    fa = (await session.execute(select(FileAsset).where(FileAsset.id == file_id))).scalars().first()
    if not fa or fa.status != "completed" or str(fa.visibility) != "public":
        raise HTTPException(404, "File not available")
    s3 = _s3_client("internal")
    range_header = request.headers.get("Range")
    params = {"Bucket": fa.bucket, "Key": fa.object_key}
    if range_header:
        params["Range"] = range_header
    try:
        obj = s3.get_object(**params)
    except ClientError as e:
        raise HTTPException(502, f"S3 get_object error: {e.response.get('Error', {})}")
    body = obj["Body"]
    status = 206 if "ContentRange" in obj else 200
    headers = {
        "Accept-Ranges": "bytes",
        "ETag": (obj.get("ETag") or "").strip('"'),
        "Cache-Control": "public, max-age=31536000, immutable",
    }
    if obj.get("ContentLength") is not None:
        headers["Content-Length"] = str(obj["ContentLength"])
    if obj.get("ContentRange"):
        headers["Content-Range"] = obj["ContentRange"]
    media_type = fa.content_type or obj.get("ContentType") or "application/octet-stream"
    _filename = filename or (fa.metadata_json or {}).get("filename") or os.path.basename(fa.object_key) or "file.bin"
    headers["Content-Disposition"] = f'{disposition}; filename="{_filename}"'
    return StreamingResponse(_iter_s3_body(body), status_code=status, media_type=media_type, headers=headers)



from typing import Optional, Tuple
import os
from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Recycle les helpers/constantes déjà présents dans s3_api.py :
# - _s3_client(purpose)
# - _api_base(request)
# - _mint_download_token(file_id, user_id, minutes)
# - _tenant_user_or_400(key)
# - FileAsset, SETTINGS

def _split_bucket_key_from_path(path: str) -> Tuple[str, str]:
    """
    Convertit un chemin "<bucket>/<object_key...>" en (bucket, object_key).
    Ex: "tmp/tenant_x/user_upload/2025/10/uid/hash/file.png"
         -> ("tmp", "tenant_x/user_upload/2025/10/uid/hash/file.png")
    """
    if not path or "/" not in path.strip("/"):
        raise HTTPException(400, "Path invalide (attendu: <bucket>/<object_key>)")
    p = path.strip("/")
    bucket, object_key = p.split("/", 1)
    if not bucket or not object_key:
        raise HTTPException(400, "Path invalide (bucket ou object_key vide)")
    return bucket, object_key


async def make_file_link_from_path(
    *,
    path: str,
    session: AsyncSession,
    # passe l'objet ApiKey si tu l'as (pour vérifier le tenant + ownership)
    key: Optional["ApiKey"] = None,
    # si tu n'as pas key, tu peux fournir explicitement tenant_id/user_id
    tenant_id: Optional[str] = None,
    user_id: Optional[str] = None,
    # choix du mode
    presign: bool = False,              # False = lien /dl/{token}, True = URL S3 présignée
    minutes: int = 60,
    # options HTTP de téléchargement
    disposition: str = "attachment",
    filename: Optional[str] = None,
    # nécessaire pour construire l’URL absolue quand presign=False
    request: Optional[Request] = None,
) -> dict:
    """
    Fabrique un lien de téléchargement à partir d'un chemin <bucket>/<object_key>.

    Retour:
      - si presign=False: {"kind":"share","link": "<base>/dl/<token>", "expires_minutes": ...}
      - si presign=True : {"kind":"presign","url": "<signed S3 URL>", "expires_minutes": ...}

    Validation:
      - vérifie l’existance du FileAsset (bucket + object_key)
      - vérifie le tenant (via key ou tenant_id)
      - exige status='completed'
    """
    # 0) Parameters / sécurité
    if key is not None:
        t_id, u_id = _tenant_user_or_400(key)
    else:
        if not tenant_id:
            raise HTTPException(400, "tenant_id requis (ou fournir key)")
        # user_id peut être None pour un service tenant-wide, mais on le garde si on veut logguer/associer
        t_id, u_id = tenant_id, (user_id or "")

    if minutes < 1 or minutes > 7 * 24 * 60:
        raise HTTPException(400, "minutes hors limites (1 .. 10080)")

    bucket, object_key = _split_bucket_key_from_path(path)

    # 1) Retrouver le FileAsset
    fa = (await session.execute(
        select(FileAsset).where(
            FileAsset.tenant_id == t_id,
            FileAsset.bucket == bucket,
            FileAsset.object_key == object_key
        )
    )).scalars().first()

    if not fa:
        raise HTTPException(404, "Fichier introuvable")
    if str(getattr(fa, "status", "")) != "completed":
        raise HTTPException(409, "Fichier pas encore disponible (status != completed)")

    # 2) Nom de fichier & content-type
    eff_filename = (
        filename
        or (fa.metadata_json or {}).get("filename")
        or os.path.basename(object_key)
        or "file.bin"
    )
    eff_content_type = fa.content_type or "application/octet-stream"

    # 3) Deux modes : share (JWT + /dl/...) OU presign (S3)
    if not presign:
        # Lien JWT → /dl/{token} (repose sur ton pipeline existant)
        # NB: _mint_download_token exige un user_id; si on n’en a pas, on met l’u_id éventuel (peut être vide)
        token = _mint_download_token(file_id=fa.id, user_id=u_id or (getattr(fa, "user_id", "") or ""), minutes=minutes)
        base = _api_base(request) if request is not None else (os.getenv("PUBLIC_BASE", "").rstrip("/") or "")
        link = f"{base}/dl/{token}" if base else f"/dl/{token}"
        return {"kind": "share", "link": link, "expires_minutes": minutes}

    # presign=True → URL S3 présignée (via endpoint public si configuré)
    s3pub = _s3_client("public")
    params = {
        "Bucket": bucket,
        "Key": object_key,
        "ResponseContentDisposition": f'{disposition}; filename="{eff_filename}"',
        "ResponseContentType": eff_content_type,
    }
    try:
        url = s3pub.generate_presigned_url(
            ClientMethod="get_object",
            Params=params,
            ExpiresIn=minutes * 60,
            HttpMethod="GET",
        )
    except Exception as e:
        raise HTTPException(502, f"Presign error: {e}")

    return {"kind": "presign", "url": url, "expires_minutes": minutes}


from pydantic import BaseModel, Field
from typing import Optional
from fastapi import Query

class MakeLinkFromPathIn(BaseModel):
    path: str = Field(..., description="Chemin '<bucket>/<object_key>'")
    presign: bool = Field(False, description="False => lien /dl/{token}, True => URL S3 présignée")
    minutes: int = Field(60, ge=1, le=7*24*60, description="Durée d'expiration")
    disposition: str = Field("attachment", pattern="^(attachment|inline)$")
    filename: Optional[str] = Field(None, description="Nom de fichier effectif (facultatif)")

@router.post("/link-from-path")
async def api_make_link_from_path(
    payload: MakeLinkFromPathIn,
    request: Request,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    """
    Fabrique un lien de téléchargement à partir d'un chemin '<bucket>/<object_key>'.
    - presign=False  => {"kind":"share","link": "<base>/dl/<token>", "expires_minutes": ...}
    - presign=True   => {"kind":"presign","url": "<signed S3 URL>", "expires_minutes": ...}
    """
    return await make_file_link_from_path(
        path=payload.path,
        session=session,
        key=key,                    # vérifie tenant/ownership via la clé
        presign=payload.presign,
        minutes=payload.minutes,
        disposition=payload.disposition,
        filename=payload.filename,
        request=request,            # nécessaire pour construire l’URL absolue (mode share)
    )

@router.get("/link-from-path")
async def api_make_link_from_path_qs(
    path: str = Query(..., description="Chemin '<bucket>/<object_key>'"),
    presign: bool = Query(False, description="False => /dl/{token}, True => URL S3 présignée"),
    minutes: int = Query(60, ge=1, le=7*24*60),
    disposition: str = Query("attachment", pattern="^(attachment|inline)$"),
    filename: Optional[str] = Query(None),
    request: Request = None,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    """
    Variante en query-params (pratique pour tester vite depuis le navigateur avec un token d'API).
    """
    return await make_file_link_from_path(
        path=path,
        session=session,
        key=key,
        presign=presign,
        minutes=minutes,
        disposition=disposition,
        filename=filename,
        request=request,
    )

@router.get("/dl-by-path")
async def api_redirect_dl_by_path(
    path: str = Query(..., description="Chemin '<bucket>/<object_key>'"),
    minutes: int = Query(60, ge=1, le=7*24*60),
    disposition: str = Query("attachment", pattern="^(attachment|inline)$"),
    filename: Optional[str] = Query(None),
    request: Request = None,
    key: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
):
    """
    Convenience: génère le lien /dl/{token} puis REDIRIGE (307) dessus.
    Utile pour tester le download en 1 clic dans un navigateur authentifié.
    """
    # On force le mode share (presign=False) pour exploiter /dl/{token}
    data = await make_file_link_from_path(
        path=path,
        session=session,
        key=key,
        presign=False,
        minutes=minutes,
        disposition=disposition,
        filename=filename,
        request=request,
    )
    if not data or data.get("kind") != "share" or not data.get("link"):
        raise HTTPException(500, "Échec de génération du lien de partage")
    return RedirectResponse(url=str(data["link"]), status_code=307)


