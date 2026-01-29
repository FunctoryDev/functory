# app.py
from fastapi import FastAPI, HTTPException, Request
import boto3, os
from botocore.config import Config

S3 = boto3.client(
    "s3",
    endpoint_url=os.environ.get("MINIO_ENDPOINT", "http://localhost:9000"),
    aws_access_key_id=os.environ["MINIO_ACCESS_KEY"],
    aws_secret_access_key=os.environ["MINIO_SECRET_KEY"],
    config=Config(s3={"addressing_style": "path"}),  # pratique sans DNS de bucket
    region_name="us-east-1",
)
BUCKET = os.environ.get("MINIO_BUCKET", "uploads")

app = FastAPI()

@app.post("/multipart/initiate")
def initiate(object_name: str, content_type: str | None = None):
    try:
        resp = S3.create_multipart_upload(
            Bucket=BUCKET, Key=object_name,
            ContentType=content_type or "application/octet-stream"
        )
        return {"uploadId": resp["UploadId"]}
    except Exception as e:
        raise HTTPException(500, f"initiate error: {e}")

@app.put("/multipart/part")
async def upload_part(object_name: str, upload_id: str, part_number: int, request: Request):
    try:
        # Lit le chunk envoyé par le client (ex: 64 MiB)
        body = await request.body()  # mémoire ≈ taille d'une part, pas 6 Go
        resp = S3.upload_part(
            Bucket=BUCKET, Key=object_name,
            UploadId=upload_id, PartNumber=part_number, Body=body
        )
        # L’ETag est indispensable pour Complete
        return {"etag": resp["ETag"].strip('"')}
    except Exception as e:
        raise HTTPException(500, f"upload_part error: {e}")

@app.post("/multipart/complete")
def complete(object_name: str, upload_id: str, parts: list[dict]):
    """parts = [{"ETag":"...", "PartNumber":1}, ...] en ordre croissant"""
    try:
        S3.complete_multipart_upload(
            Bucket=BUCKET, Key=object_name,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts}
        )
        return {"ok": True}
    except Exception as e:
        raise HTTPException(500, f"complete error: {e}")

@app.post("/multipart/abort")
def abort(object_name: str, upload_id: str):
    S3.abort_multipart_upload(Bucket=BUCKET, Key=object_name, UploadId=upload_id)
    return {"aborted": True}
