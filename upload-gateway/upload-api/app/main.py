from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Any
from tempfile import SpooledTemporaryFile
from .config import settings
from .s3_client import get_s3
from botocore.exceptions import ClientError, EndpointConnectionError
import orjson
import logging

logger = logging.getLogger("upload-api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="Upload Gateway → MinIO (multipart proxy)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

S3 = get_s3()
BUCKET = settings.MINIO_BUCKET
PART_MIN = settings.PART_MIN_MB * 1024 * 1024
PART_MAX = settings.PART_MAX_MB * 1024 * 1024
MAX_FILE = settings.MAX_FILE_GB * 1024 * 1024 * 1024


def ensure_bucket_exists() -> bool:
    """
    Vérifie l'existence du bucket, et le crée si besoin.
    Renvoie True si OK, False si l'endpoint est injoignable.
    """
    try:
        S3.head_bucket(Bucket=BUCKET)
        logger.info("S3 OK: endpoint=%s bucket=%s (exists)", settings.MINIO_ENDPOINT, BUCKET)
        return True
    except EndpointConnectionError as e:
        logger.error("S3 KO (endpoint unreachable): %s  endpoint=%s", e, settings.MINIO_ENDPOINT)
        return False
    except ClientError as e:
        err = e.response.get("Error", {}) if hasattr(e, "response") else {}
        code = err.get("Code") or e.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        logger.warning("head_bucket error: code=%s err=%s", code, err)
        # Cas bucket manquant
        if code in ("404", 404, "NoSuchBucket", "NotFound", "400", 400):
            try:
                S3.create_bucket(Bucket=BUCKET)
                logger.info("Bucket created: %s", BUCKET)
                return True
            except ClientError as ce:
                err2 = ce.response.get("Error", {}) if hasattr(ce, "response") else {}
                code2 = err2.get("Code")
                if code2 in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
                    logger.info("Bucket already present after race: %s", BUCKET)
                    return True
                logger.error("create_bucket failed: code=%s err=%s", code2, err2)
                raise
        # Autres erreurs (ex: AccessDenied)
        logger.error("head_bucket failed (not recoverable): %s", err)
        raise


@app.on_event("startup")
def on_startup():
    try:
        ok = ensure_bucket_exists()
        logger.info(
            "Startup complete — MinIO endpoint=%s bucket=%s ready=%s",
            settings.MINIO_ENDPOINT,
            BUCKET,
            ok,
        )
    except Exception as e:
        logger.warning(f"MinIO startup check skipped (non-fatal): {e}")


@app.get("/healthz")
def healthz():
    s3_ok = False
    try:
        s3_ok = ensure_bucket_exists()
    except Exception:
        s3_ok = False
    return {"ok": True, "bucket": BUCKET, "s3": s3_ok, "endpoint": settings.MINIO_ENDPOINT}


def json_response(data: Any):
    return orjson.loads(orjson.dumps(data))


@app.post("/multipart/initiate")
def initiate(payload: Dict[str, Any]):
    object_name = payload.get("object_name")
    if not object_name:
        raise HTTPException(400, "object_name is required")

    content_type = payload.get("content_type") or "application/octet-stream"
    total_size = payload.get("total_size")  # optionnel (pour contrôle applicatif)
    if total_size and int(total_size) > MAX_FILE:
        raise HTTPException(413, f"File too large (> {settings.MAX_FILE_GB} GiB)")

    try:
        # S'assure que le bucket existe (utile si MinIO a été vidé entre-temps)
        if not ensure_bucket_exists():
            raise HTTPException(503, f"MinIO unreachable at {settings.MINIO_ENDPOINT}")

        resp = S3.create_multipart_upload(
            Bucket=BUCKET,
            Key=object_name,
            ContentType=content_type,
        )
        return json_response({"uploadId": resp["UploadId"]})
    except ClientError as e:
        err = e.response.get("Error", {}) if hasattr(e, "response") else {}
        logger.exception("initiate failed: %s", err)
        code = err.get("Code")
        # Erreurs parlantes côté client
        if code in ("NoSuchBucket",):
            raise HTTPException(424, "Bucket missing; server failed to auto-create it")
        if code in ("AccessDenied", "InvalidAccessKeyId", "SignatureDoesNotMatch"):
            raise HTTPException(403, f"S3 credentials invalid for bucket {BUCKET}")
        raise HTTPException(500, f"initiate error: {err or str(e)}")
    except EndpointConnectionError:
        logger.exception("initiate failed: endpoint unreachable")
        raise HTTPException(503, f"MinIO unreachable at {settings.MINIO_ENDPOINT}")
    except Exception as e:
        logger.exception("initiate failed (unexpected)")
        raise HTTPException(500, f"initiate error: {e}")


@app.put("/multipart/part")
async def upload_part(
    request: Request,
    object_name: str,
    upload_id: str,
    part_number: int,
    is_last: int = 0,
):
    """
    Reçoit une "part" brute en body.
    - Contrôle une plage de taille [PART_MIN, PART_MAX] sauf si is_last=1.
    - Streame vers un fichier spooling (mémoire puis disque) pour ne pas saturer la RAM.
    """
    # Lire en stream → écrire dans fichier spoolé (mémoire puis disque au-delà d’un seuil)
    bytes_written = 0
    spool_max_mem = max(PART_MAX, 8 * 1024 * 1024)  # garde en RAM si petit; déborde sur disque au-delà
    tmp = SpooledTemporaryFile(max_size=spool_max_mem)
    try:
        async for chunk in request.stream():
            tmp.write(chunk)
            bytes_written += len(chunk)
            if bytes_written > PART_MAX:
                raise HTTPException(413, f"part too large (> {settings.PART_MAX_MB} MiB)")
        tmp.seek(0)

        if not is_last and bytes_written < PART_MIN:
            raise HTTPException(413, f"part too small (< {settings.PART_MIN_MB} MiB) for non-last part")

        resp = S3.upload_part(
            Bucket=BUCKET,
            Key=object_name,
            UploadId=upload_id,
            PartNumber=int(part_number),
            Body=tmp,  # file-like; boto3 streame depuis tmp sans charger en RAM
        )
        etag = resp["ETag"].strip('"')
        return json_response({"etag": etag, "bytes": bytes_written})
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("upload_part failed")
        raise HTTPException(500, f"upload_part error: {e}")
    finally:
        try:
            tmp.close()
        except Exception:
            pass


@app.post("/multipart/complete")
def complete(payload: Dict[str, Any]):
    """
    payload.parts = [{"ETag":"...","PartNumber":1}, ...] en ordre croissant
    """
    object_name = payload.get("object_name")
    upload_id = payload.get("upload_id")
    parts = payload.get("parts") or []

    if not object_name or not upload_id or not parts:
        raise HTTPException(400, "object_name, upload_id, parts required")

    try:
        resp = S3.complete_multipart_upload(
            Bucket=BUCKET,
            Key=object_name,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts},
        )
        return json_response({"ok": True, "location": resp.get("Location")})
    except Exception as e:
        logger.exception("complete failed")
        raise HTTPException(500, f"complete error: {e}")


@app.post("/multipart/abort")
def abort(payload: Dict[str, Any]):
    object_name = payload.get("object_name")
    upload_id = payload.get("upload_id")
    if not object_name or not upload_id:
        raise HTTPException(400, "object_name, upload_id required")
    try:
        S3.abort_multipart_upload(Bucket=BUCKET, Key=object_name, UploadId=upload_id)
        return json_response({"aborted": True})
    except Exception as e:
        raise HTTPException(500, f"abort error: {e}")


@app.get("/multipart/list-parts")
def list_parts(object_name: str, upload_id: str):
    """Pour reprendre un upload interrompu: connaître les parts déjà présentes."""
    try:
        resp = S3.list_parts(Bucket=BUCKET, Key=object_name, UploadId=upload_id)
        parts = [
            {"PartNumber": p["PartNumber"], "ETag": p["ETag"].strip('"'), "Size": p["Size"]}
            for p in resp.get("Parts", [])
        ]
        return json_response({"parts": parts})
    except Exception as e:
        raise HTTPException(500, f"list_parts error: {e}")
