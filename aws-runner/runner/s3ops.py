from __future__ import annotations

from typing import Optional, Any

import boto3

from .config import cfg

_s3: Any = None


def s3():
    """Lazily instantiate and return an S3 client scoped to cfg.region."""
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", region_name=cfg.region)
    return _s3


def download(key: str, dest_path: str) -> None:
    """Download s3://{cfg.bucket}/{key} to a local file."""
    s3().download_file(cfg.bucket, key, dest_path)


def upload(src_path: str, key: str, content_type: Optional[str] = None) -> None:
    """Upload a local file to s3://{cfg.bucket}/{key} with optional ContentType."""
    extra = {"ContentType": content_type} if content_type else {}
    s3().upload_file(src_path, cfg.bucket, key, ExtraArgs=extra)


def put_text(key: str, text: str) -> None:
    """Put a small UTF-8 text object to S3."""
    s3().put_object(
        Bucket=cfg.bucket,
        Key=key,
        Body=text.encode("utf-8"),
        ContentType="text/plain",
    )


def get_text(key: str) -> str:
    """Get a UTF-8 text object from S3 and decode as UTF-8."""
    obj = s3().get_object(Bucket=cfg.bucket, Key=key)
    return obj["Body"].read().decode("utf-8")
