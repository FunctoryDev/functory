# apis/gateway/config.py
"""
Configuration and constants for the gateway API.
"""
from __future__ import annotations

import os
import pathlib
from decimal import Decimal
from typing import Optional, List

from core import SETTINGS


# ============================ HELPER ==========================================

def _get(name: str, default: Optional[str] = None) -> Optional[str]:
    """Get config value from ENV first, then SETTINGS, then default."""
    if os.getenv(name) is not None:
        return os.getenv(name)
    return getattr(SETTINGS, name.lower(), default) if hasattr(SETTINGS, name.lower()) else default


# ============================ SERVER CONFIG ===================================

SERVER_BASE = (_get("SK_SERVER_BASE", "http://localhost:8787") or "").rstrip("/")
SERVER_MODE = (_get("SK_SERVER_MODE", "gateway") or "gateway").strip().lower()
if SERVER_MODE not in ("gateway", "direct"):
    SERVER_MODE = "gateway"

TRUSTED_CIDRS: List[str] = [
    c.strip() for c in (_get("SK_SIDECAR_TRUSTED_CIDRS", "") or "").split(",") if c.strip()
]
HTTP_TIMEOUT = float(_get("SK_HTTP_TIMEOUT", "180") or "180")
HTTP_RETRIES = int(_get("SK_HTTP_RETRIES", "2") or "2")


# ============================ EXECUTOR ROUTING ================================

EXECUTOR_DEFAULT = (_get("EXECUTOR_DEFAULT", "cluster") or "cluster").strip().lower()
MODAL_ENDPOINT_URL = _get("MODAL_ENDPOINT_URL")
MODAL_AUTH_HEADER = _get("MODAL_AUTH_HEADER", "Authorization")
MODAL_AUTH_VALUE = _get("MODAL_AUTH_VALUE")
MODAL_HEADERS_JSON = _get("MODAL_HEADERS_JSON")


# ============================ DOWNLOAD LINKS ==================================

DOWNLOAD_JWT_SECRET = (
    os.getenv("DOWNLOAD_JWT_SECRET")
    or os.getenv("JWT_SECRET")
    or SETTINGS.jwt_secret  # Use the actual jwt_secret from SETTINGS as fallback
)
DOWNLOAD_JWT_TTL_SECONDS = int(os.getenv("DOWNLOAD_JWT_TTL_SECONDS", "900") or "900")


# ============================ PRESIGN CONFIG ==================================

try:
    PRESIGN_TTL_MINUTES = int(os.getenv("SK_FILES_PRESIGN_MINUTES", "60") or "60")
except Exception:
    PRESIGN_TTL_MINUTES = 60


# ============================ DEMO MODE =======================================

DEMO_ENABLED = (_get("GATEWAY_IP_DEMO_ENABLED", "true") or "true").lower() in ("1", "true", "yes", "on")
DEMO_UPSTREAM_API_KEY = os.getenv("DEMO_UPSTREAM_API_KEY")


# ============================ LOGS CONFIG =====================================

RUN_LOGS_FLUSH_INTERVAL_SECONDS = int(_get("RUN_LOGS_FLUSH_INTERVAL_SECONDS", "0") or "0")
RUN_LOGS_KEEP_CHECKPOINTS = (_get("RUN_LOGS_KEEP_CHECKPOINTS", "false") or "false").lower() in ("1", "true", "yes", "on")
LOGS_BACKEND = (_get("RUN_LOGS_BACKEND", "minio") or "minio").lower()
RUN_LOGS_PREFIX = (_get("RUN_LOGS_PREFIX", "runs") or "runs").strip("/")


# ============================ MINIO / S3 CONFIG ===============================

MINIO_ENDPOINT = _get("MINIO_ENDPOINT")
MINIO_SECURE = (_get("MINIO_SECURE", "false") or "false").lower() in ("1", "true", "yes", "on")
MINIO_ACCESS_KEY = _get("MINIO_ACCESS_KEY")
MINIO_SECRET_KEY = _get("MINIO_SECRET_KEY")
MINIO_BUCKET = "private"

LOGS_LOCAL_DIR = pathlib.Path(_get("RUN_LOGS_LOCAL_DIR", "/tmp/run-logs")).resolve()
LOGS_LOCAL_DIR.mkdir(parents=True, exist_ok=True)


# ============================ STREAM TUNABLES =================================

STREAM_FILTER_ENABLED = (_get("SK_STREAM_FILTER", "on") or "on").lower() in ("1", "true", "on", "yes")
STREAM_PARSE_SSE_ENABLED = (_get("SK_STREAM_PARSE_SSE", "on") or "on").lower() in ("1", "true", "on", "yes")
STREAM_ASYNC_LOGS_ENABLED = (_get("SK_STREAM_ASYNC_LOGS", "on") or "on").lower() in ("1", "true", "on", "yes")

try:
    STREAM_CHUNK_SIZE = int(_get("SK_STREAM_CHUNK_SIZE", "65536") or "65536")
except Exception:
    STREAM_CHUNK_SIZE = 65536

STREAM_DROP_ON_BACKPRESSURE = (_get("SK_STREAM_DROP_ON_BACKPRESSURE", "on") or "on").lower() in ("1", "true", "on", "yes")

try:
    STREAM_YIELD_EVERY_BYTES = int(_get("SK_STREAM_YIELD_EVERY", "524288") or "524288")
except Exception:
    STREAM_YIELD_EVERY_BYTES = 524288


# ============================ BUCKETS =========================================

BUCKET_PUBLIC = os.getenv("BUCKET_PUBLIC", "public")
BUCKET_PRIVATE = os.getenv("BUCKET_PRIVATE", "private")
BUCKET_TMP = os.getenv("BUCKET_TMP", "tmp")

try:
    MAX_INGEST_SIZE_MB = int(os.getenv("SK_MAX_INGEST_SIZE_MB", "100") or "100")
except Exception:
    MAX_INGEST_SIZE_MB = 100


# ============================ BILLING =========================================

# Micro-tokens factor: 1 old token = 1000 micro-tokens
MICROTOKENS_FACTOR = Decimal("1000")

# Default rate for editor runs (tokens per second) - ~$10/hour = 10M tokens/hour = ~2778/sec
EDITOR_DEFAULT_PRICE_PER_SECOND = int(_get("EDITOR_DEFAULT_PRICE_PER_SECOND", "2778") or "2778")
