# apis/s3_api.py
from __future__ import annotations

import asyncio
import os
import re
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import boto3
from botocore.client import Config as BotoConfig
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from jose import jwt

from core import SETTINGS, dep_api_key, ApiKey  # auth & config existants

router = APIRouter(prefix="/s3", tags=["s3"])

# ============================ CONFIG =========================================

def _get(name: str, default: Optional[str] = None) -> Optional[str]:
    if os.getenv(name) is not None:
        return os.getenv(name)
    return getattr(SETTINGS, name.lower(), default) if hasattr(SETTINGS, name.lower()) else default

_S3_CLIENT = None
def _s3_client():
    global _S3_CLIENT
    if _S3_CLIENT is not None:
        return _S3_CLIENT
    region = _get("AWS_REGION") or "us-east-1"
    endpoint_url = _get("S3_ENDPOINT_URL")
    ak = _get("AWS_ACCESS_KEY_ID")
    sk = _get("AWS_SECRET_ACCESS_KEY")
    force_path = str(_get("S3_FORCE_PATH_STYLE", "false")).lower() in ("1", "true", "yes", "on")
    _S3_CLIENT = boto3.client(
        "s3",
        region_name=region,
        endpoint_url=endpoint_url,
        aws_access_key_id=ak,
        aws_secret_access_key=sk,
        config=BotoConfig(signature_version="s3v4", s3={"addressing_style": "path" if force_path else "virtual"}),
    )
    return _S3_CLIENT

def _require_bucket() -> str:
    b = _get("S3_BUCKET")
    if not b:
        raise HTTPException(500, "S3_BUCKET manquant dans la configuration.")
    return b

# Sécurité par défaut (overridable via ENV/SETTINGS)
ALLOWED_CT = set(
    (getattr(SETTINGS, "s3_allowed_content_types", None) or
     os.getenv("S3_ALLOWED_CONTENT_TYPES", "text/plain,text/csv,application/json,application/pdf,image/png,image/jpeg")
    ).split(",")
)
MAX_BYTES_DEFAULT = int(getattr(SETTINGS, "s3_upload_max_bytes", os.getenv("S3_UPLOAD_MAX_BYTES") or 50 * 1024 * 1024))  # 50 MB
REQUIRE_SSE = str(getattr(SETTINGS, "s3_require_sse", os.getenv("S3_REQUIRE_SSE") or "true")).lower() in ("1","true","yes","on")

# ============================ HELPERS ========================================

def _slug(s: str, keep: str = "._-") -> str:
    s = s.strip()
    s = re.sub(r"[^\w" + re.escape(keep) + r"]+", "-", s, flags=re.UNICODE)
    return re.sub(r"-{2,}", "-", s).strip("-").lower() or "file"

def _make_object_key(tenant_id: str, user_id: str, filename: str, prefix: Optional[str]) -> str:
    now = datetime.utcnow()
    date_path = f"{now:%Y/%m/%d}"
    safe_name = _slug(filename)
    uid = uuid.uuid4().hex[:12]
    base = f"tenants/{tenant_id}/users/{user_id}"
    if prefix:
        prefix = "/".join(_slug(p) for p in prefix.split("/") if p.strip())
        base = f"{base}/{prefix}"
    return f"{base}/{date_path}/{uid}__{safe_name}"

def _guard_tenant_key(key: str, tenant_id: str) -> None:
    allowed_prefix = f"tenants/{tenant_id}/"
    if not key.startswith(allowed_prefix):
        raise HTTPException(403, f"Key hors scope tenant (doit commencer par '{allowed_prefix}')")

# ============================ SCHEMAS ========================================

class UploadPOSTIn(BaseModel):
    filename: str = Field(..., description="Nom du fichier (ex: report.pdf)")
    content_type: str = Field(..., description="Content-Type exact qui sera posté")
    prefix: Optional[str] = Field(None, description="Sous-dossier logique (ex: 'inbox' / 'datasets/raw')")
    max_bytes: Optional[int] = Field(None, ge=1, le=1024*1024*1024, description="Taille max autorisée (octets)")
    expires_s: int = Field(600, ge=60, le=24*3600, description="Validité du formulaire presigné (sec)")

class UploadPOSTOut(BaseModel):
    method: str = "POST"
    url: str
    fields: Dict[str, str]
    bucket: str
    key: str
    expires_s: int
    finalize_token: str = Field(..., description="JWT à renvoyer à /s3/finalize après upload")

class FinalizeIn(BaseModel):
    key: str
    finalize_token: str

class DownloadURLOut(BaseModel):
    method: str = "GET"
    url: str
    bucket: str
    key: str
    expires_s: int

class ListItem(BaseModel):
    key: str
    size: int
    etag: Optional[str] = None
    last_modified: Optional[str] = None

class ListResponse(BaseModel):
    bucket: str
    prefix: str
    items: List[ListItem]
    next_token: Optional[str] = None

# ============================ ENDPOINTS ======================================

@router.post("/upload-post", response_model=UploadPOSTOut)
async def create_upload_post(
    payload: UploadPOSTIn,
    key_auth: ApiKey = Depends(dep_api_key),
):
    """
    Génére un **presigned POST** (multipart/form-data) avec *policy* S3 :
      - Clé imposée dans l'espace du tenant + user
      - Content-Type verrouillé
      - content-length-range (taille max)
      - chiffrement SSE (AES256) imposé
      - tags initiaux: tenant=<id>&state=pending
    Le client doit ensuite appeler /s3/finalize pour marquer l’objet 'ready'.
    """
    if payload.content_type not in ALLOWED_CT:
        raise HTTPException(415, f"Content-Type non autorisé. Autorisés: {', '.join(sorted(ALLOWED_CT))}")
    max_bytes = int(payload.max_bytes or MAX_BYTES_DEFAULT)

    bucket = _require_bucket()
    client = _s3_client()
    key = _make_object_key(key_auth.tenant_id, key_auth.user_id, payload.filename, payload.prefix)

    # Tags initiaux "pending"
    tagging = f"tenant={key_auth.tenant_id}&state=pending"
    fields = {
        "key": key,
        "Content-Type": payload.content_type,
        "x-amz-tagging": tagging,
    }
    conditions: List[Any] = [
        {"key": key},                                 # clé exacte imposée
        ["eq", "$Content-Type", payload.content_type],
        ["content-length-range", 1, max_bytes],
        ["eq", "$x-amz-tagging", tagging],
    ]
    if REQUIRE_SSE:
        fields["x-amz-server-side-encryption"] = "AES256"
        conditions.append(["eq", "$x-amz-server-side-encryption", "AES256"])

    try:
        presigned = await asyncio.to_thread(
            client.generate_presigned_post,
            Bucket=bucket,
            Fields=fields,
            Conditions=conditions,
            ExpiresIn=int(payload.expires_s),
        )
    except Exception as e:
        raise HTTPException(502, f"Erreur S3 (presigned POST) : {e}")

    # Token de finalisation (stateless, idempotent)
    now = datetime.utcnow()
    exp = now + timedelta(seconds=int(payload.expires_s) + 3600)  # marge pour finalize après upload
    token_claims = {
        "iss": "s3_upload",
        "sub": key_auth.user_id,
        "tid": key_auth.tenant_id,
        "key": key,
        "ct": payload.content_type,
        "max": max_bytes,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    finalize_token = jwt.encode(token_claims, SETTINGS.jwt_secret, algorithm="HS256")

    return UploadPOSTOut(
        url=presigned["url"],
        fields=presigned["fields"],
        bucket=bucket,
        key=key,
        expires_s=payload.expires_s,
        finalize_token=finalize_token,
    )


@router.post("/finalize")
async def finalize_upload(
    data: FinalizeIn,
    key_auth: ApiKey = Depends(dep_api_key),
):
    """
    Vérifie l’objet uploadé (HEAD + tags) puis marque `state=ready`.
    - refuse si key hors tenant, CT inattendu, taille > max, ou token invalide.
    """
    _guard_tenant_key(data.key, key_auth.tenant_id)

    try:
        claims = jwt.decode(data.finalize_token, SETTINGS.jwt_secret, algorithms=["HS256"])
    except Exception as e:
        raise HTTPException(401, f"finalize_token invalide: {e}")

    if claims.get("tid") != key_auth.tenant_id or claims.get("key") != data.key:
        raise HTTPException(403, "Token/clé non concordants pour ce tenant")

    bucket = _require_bucket()
    client = _s3_client()

    # HEAD pour contrôler taille & CT
    try:
        head = await asyncio.to_thread(client.head_object, Bucket=bucket, Key=data.key)
    except Exception as e:
        raise HTTPException(404, f"Objet introuvable (HEAD) : {e}")

    size = int(head.get("ContentLength") or 0)
    ct = head.get("ContentType") or ""
    if size < 1 or size > int(claims.get("max") or MAX_BYTES_DEFAULT):
        raise HTTPException(413, f"Taille invalide ({size} bytes)")
    if ct != claims.get("ct"):
        raise HTTPException(415, f"Content-Type inattendu: {ct}")

    # Vérifie tag 'pending' puis bascule en 'ready'
    try:
        tags = await asyncio.to_thread(client.get_object_tagging, Bucket=bucket, Key=data.key)
        kv = {t["Key"]: t["Value"] for t in (tags.get("TagSet") or []) if t.get("Key")}
        if kv.get("tenant") != key_auth.tenant_id:
            raise HTTPException(403, "Tag tenant manquant ou invalide")
        # Place en ready
        await asyncio.to_thread(
            client.put_object_tagging,
            Bucket=bucket,
            Key=data.key,
            Tagging={"TagSet": [{"Key": "tenant", "Value": key_auth.tenant_id}, {"Key": "state", "Value": "ready"}]},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Erreur sur les tags: {e}")

    return {"status": "ok", "key": data.key, "size": size, "content_type": ct, "state": "ready"}


@router.get("/download-url", response_model=DownloadURLOut)
async def create_download_url(
    key: str = Query(..., description="Clé S3 (tenants/.../fichier)"),
    expires_s: int = Query(900, ge=60, le=24*3600),
    key_auth: ApiKey = Depends(dep_api_key),
):
    _guard_tenant_key(key, key_auth.tenant_id)
    bucket = _require_bucket()
    client = _s3_client()

    # Exige state=ready
    try:
        tags = await asyncio.to_thread(client.get_object_tagging, Bucket=bucket, Key=key)
        kv = {t["Key"]: t["Value"] for t in (tags.get("TagSet") or []) if t.get("Key")}
        if kv.get("tenant") != key_auth.tenant_id or kv.get("state") != "ready":
            raise HTTPException(403, "Objet non finalisé ou hors tenant")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Erreur tags (download): {e}")

    try:
        url = await asyncio.to_thread(
            client.generate_presigned_url,
            ClientMethod="get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=int(expires_s),
        )
    except Exception as e:
        raise HTTPException(502, f"Erreur S3 (presign GET) : {e}")

    return DownloadURLOut(url=url, bucket=bucket, key=key, expires_s=expires_s)


@router.get("/list", response_model=ListResponse)
async def list_objects(
    prefix: Optional[str] = Query(None, description="Sous-répertoire relatif au tenant (ex: 'inbox/')"),
    max_keys: int = Query(100, ge=1, le=1000),
    next_token: Optional[str] = Query(None),
    require_ready: bool = Query(True, description="Filtrer aux objets taggés state=ready"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    bucket = _require_bucket()
    client = _s3_client()

    base_prefix = f"tenants/{key_auth.tenant_id}/"
    if prefix:
        safe = "/".join(_slug(p) for p in prefix.split("/") if p.strip())
        list_prefix = base_prefix + (safe.rstrip("/") + "/")
    else:
        list_prefix = base_prefix

    try:
        kwargs = {"Bucket": bucket, "Prefix": list_prefix, "MaxKeys": max_keys}
        if next_token:
            kwargs["ContinuationToken"] = next_token
        resp = await asyncio.to_thread(client.list_objects_v2, **kwargs)
    except Exception as e:
        raise HTTPException(502, f"Erreur S3 (list) : {e}")

    contents = resp.get("Contents", []) or []
    items: List[ListItem] = []
    for obj in contents:
        k = obj.get("Key")
        if not k: 
            continue
        if require_ready:
            try:
                tags = await asyncio.to_thread(client.get_object_tagging, Bucket=bucket, Key=k)
                kv = {t["Key"]: t["Value"] for t in (tags.get("TagSet") or []) if t.get("Key")}
                if kv.get("tenant") != key_auth.tenant_id or kv.get("state") != "ready":
                    continue
            except Exception:
                continue
        items.append(
            ListItem(
                key=k,
                size=int(obj.get("Size") or 0),
                etag=(obj.get("ETag") or "").strip('"') or None,
                last_modified=(obj.get("LastModified").isoformat() if obj.get("LastModified") else None),
            )
        )
    return ListResponse(bucket=bucket, prefix=list_prefix, items=items, next_token=resp.get("NextContinuationToken"))
