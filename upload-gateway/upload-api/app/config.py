from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List
import json

class Settings(BaseSettings):
    # MinIO / S3
    MINIO_ENDPOINT: str = "http://127.0.0.1:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    S3_ADDRESSING_STYLE: str = "path"  # "virtual" ou "path"
    S3_REGION: str = "us-east-1"
    S3_SECURE: bool = False
    MINIO_BUCKET: str = "uploads"

    # API
    CORS_ALLOW_ORIGINS: List[str] = ["*"]
    API_PORT: int = 8787

    # Contraintes
    PART_MIN_MB: int = 5
    PART_MAX_MB: int = 256
    MAX_FILE_GB: int = 64

    @field_validator("CORS_ALLOW_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return [v]
        return v

settings = Settings()  # charge depuis env
