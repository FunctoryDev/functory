import boto3
from botocore.config import Config
from .config import settings
import os

def get_s3():
    return boto3.client(
        "s3",
        endpoint_url=settings.MINIO_ENDPOINT,
        aws_access_key_id=settings.MINIO_ACCESS_KEY,
        aws_secret_access_key=settings.MINIO_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(
            s3={"addressing_style": settings.S3_ADDRESSING_STYLE},
            retries={"max_attempts": 5, "mode": "standard"},
            connect_timeout=10,
            read_timeout=300,
        ),
        use_ssl=settings.S3_SECURE,
        verify=(os.getenv("S3_VERIFY", "true").lower() == "true"),
    )
