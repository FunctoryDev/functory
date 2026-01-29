# apis/gateway/services/logs.py
"""
Run logs recorder service.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import pathlib
import queue
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional

from core import FileAsset, Run, SessionLocal, utcnow

from ..config import (
    MINIO_ENDPOINT,
    MINIO_SECURE,
    MINIO_ACCESS_KEY,
    MINIO_SECRET_KEY,
    MINIO_BUCKET,
    LOGS_BACKEND,
    RUN_LOGS_PREFIX,
    RUN_LOGS_FLUSH_INTERVAL_SECONDS,
    RUN_LOGS_KEEP_CHECKPOINTS,
    STREAM_DROP_ON_BACKPRESSURE,
)

# Optional Minio import
try:
    from minio import Minio
except ImportError:
    Minio = None


class RunLogRecorder:
    """
    Spool SSE chunks into a temporary file.
    At the end:
      - if MinIO configured and lib installed -> upload
      - else: keep locally
    Creates a FileAsset (asset_kind='run_log') tagged by run_id.
    """

    def __init__(
        self,
        run_id: str,
        tenant_id: Optional[str] = None,
        user_id: Optional[str] = None,
        *,
        async_writer: bool = True
    ):
        self.tenant_id = tenant_id
        self.user_id = user_id
        self.run_id = run_id
        self.tmp_path = pathlib.Path(tempfile.mkstemp(prefix=f"run-{run_id}-", suffix=".sse")[1])
        self._fh = open(self.tmp_path, "ab", buffering=64 * 1024)
        self._sha256 = hashlib.sha256()
        self._size = 0
        self._last_cp = time.time()
        self._cp_keys: List[str] = []
        self._dropped = 0

        self._async = bool(async_writer)
        self._q: Optional[queue.Queue[Optional[bytes]]] = None
        self._tw: Optional[threading.Thread] = None
        if self._async:
            self._q = queue.Queue(maxsize=64)
            self._tw = threading.Thread(target=self._writer_loop, name=f"runlog-{run_id}", daemon=True)
            self._tw.start()

    def _writer_loop(self):
        assert self._q is not None
        while True:
            chunk = self._q.get()
            if chunk is None:
                break
            try:
                self._fh.write(chunk)
                self._sha256.update(chunk)
                self._size += len(chunk)
            except Exception:
                pass

    def enqueue(self, chunk: bytes):
        """Queue a chunk for the writer thread (non-blocking if possible)."""
        if not chunk:
            return
        if self._async and self._q is not None:
            try:
                self._q.put_nowait(chunk)
                return
            except queue.Full:
                if STREAM_DROP_ON_BACKPRESSURE:
                    self._dropped += 1
                    return
        try:
            self._fh.write(chunk)
            self._sha256.update(chunk)
            self._size += len(chunk)
        except Exception:
            pass

    def write(self, chunk: bytes):
        """Backward-compatible write method."""
        self.enqueue(chunk)

    def _minio_endpoint_and_secure(self) -> tuple[str, bool]:
        """Normalize endpoint for Minio client."""
        ep = os.getenv("MINIO_INTERNAL_ENDPOINT", os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000")) or ""
        secure = MINIO_SECURE
        host = ep
        if "://" in ep:
            from urllib.parse import urlparse
            u = urlparse(ep)
            host = u.netloc or u.path
            secure = (u.scheme.lower() == "https")
        return host, secure

    def _minio_client(self) -> Optional["Minio"]:
        if LOGS_BACKEND != "minio":
            return None
        if not (MINIO_ENDPOINT and MINIO_ACCESS_KEY and MINIO_SECRET_KEY and Minio):
            return None
        host, secure = self._minio_endpoint_and_secure()
        return Minio(host, access_key=MINIO_ACCESS_KEY, secret_key=MINIO_SECRET_KEY, secure=secure)

    def object_name(self) -> str:
        """Final S3 key for logs."""
        if self.tenant_id:
            uid = self.user_id or "anonymous"
            return f"{self.tenant_id}/runs/{uid}/{self.run_id}/logs.sse"
        return f"{RUN_LOGS_PREFIX}/{self.run_id}/logs.sse"

    def _checkpoint_object_name(self) -> str:
        ts = int(time.time())
        if self.tenant_id:
            uid = self.user_id or "anonymous"
            return f"{self.tenant_id}/runs/{uid}/{self.run_id}/checkpoints/{ts}.sse"
        return f"{RUN_LOGS_PREFIX}/{self.run_id}/checkpoints/{ts}.sse"

    def maybe_checkpoint(self):
        """Upload a checkpoint if configured."""
        if RUN_LOGS_FLUSH_INTERVAL_SECONDS <= 0:
            return
        client = self._minio_client()
        if not client:
            return
        now = time.time()
        if (now - self._last_cp) < RUN_LOGS_FLUSH_INTERVAL_SECONDS:
            return
        try:
            found = client.bucket_exists(MINIO_BUCKET)
            if not found:
                client.make_bucket(MINIO_BUCKET)
            ck = self._checkpoint_object_name()
            with open(self.tmp_path, "rb") as data:
                client.put_object(
                    MINIO_BUCKET, ck, data,
                    length=self._size,
                    content_type="text/event-stream"
                )
            self._cp_keys.append(ck)
            self._last_cp = now
        except Exception as e:
            print(f"[logs] checkpoint upload failed for run {self.run_id}: {e}")

    async def finalize(self, tenant_id: str, user_id: Optional[str]) -> Dict[str, Any]:
        """Finalize the log file and create a FileAsset."""
        # Stop writer thread
        try:
            if self._async and self._q is not None:
                self._q.put(None)
            if self._async and self._tw is not None:
                self._tw.join(timeout=2.0)
        except Exception:
            pass

        try:
            self._fh.flush()
        finally:
            self._fh.close()

        s3_bucket = None
        s3_key = None
        content_type = "text/event-stream"
        etag = None

        client = self._minio_client()
        if client:
            try:
                found = await asyncio.to_thread(client.bucket_exists, MINIO_BUCKET)
                if not found:
                    await asyncio.to_thread(client.make_bucket, MINIO_BUCKET)
                s3_bucket = MINIO_BUCKET
                s3_key = self.object_name()
                with open(self.tmp_path, "rb") as data:
                    res = await asyncio.to_thread(
                        client.put_object,
                        MINIO_BUCKET, s3_key, data,
                        self._size,
                        content_type
                    )
                try:
                    etag = getattr(res, "etag", None) or etag
                except Exception:
                    pass
            except Exception as e:
                print(f"[logs] MinIO upload failed for run {self.run_id}: {e}")

        # Create FileAsset
        async with SessionLocal() as s:
            fa = FileAsset(
                tenant_id=tenant_id,
                user_id=user_id or "00000000-0000-0000-0000-000000000000",
                bucket="private",
                object_key=self.object_name(),
                asset_kind="run_log",
                visibility="private",
                content_type=content_type,
                size_bytes=self._size,
                etag=etag,
                sha256=self._sha256.hexdigest(),
                status="completed",
                metadata_json={"run_id": self.run_id},
                tags_json={"s3_bucket": s3_bucket, "s3_key": s3_key} if s3_bucket and s3_key else {},
                completed_at=utcnow(),
            )
            s.add(fa)
            await s.flush()

            # Snapshot pointer in Run
            try:
                run = await s.get(Run, self.run_id)
                if run is not None:
                    try:
                        params = dict(run.parameters or {})
                    except Exception:
                        params = {}

                    params.setdefault("_run_log", {})
                    params["_run_log"].update({
                        "file_asset_id": getattr(fa, "id", None),
                        "bucket": fa.bucket,
                        "object_key": fa.object_key,
                        "s3_bucket": s3_bucket,
                        "s3_key": s3_key,
                        "size": self._size,
                        "sha256": self._sha256.hexdigest(),
                    })
                    run.parameters = params
                    await s.flush()
            except Exception as e:
                print(f"[logs] unable to snapshot _run_log for run {self.run_id}: {e}")

            await s.commit()
            print(
                f"[logs] saved run logs: run_id={self.run_id} fa_id={fa.id} "
                f"backend={{'minio' if s3_bucket else 'local'}} "
                f"path={{'s3://'+s3_bucket+'/'+s3_key if s3_bucket and s3_key else str(self.tmp_path)}} "
                f"size={self._size}B dropped={self._dropped}"
            )

        # Cleanup temp file
        try:
            if s3_bucket and s3_key and self.tmp_path.exists():
                self.tmp_path.unlink(missing_ok=True)
        except Exception:
            pass

        # Cleanup checkpoints
        client2 = self._minio_client()
        if client2 and self._cp_keys and not RUN_LOGS_KEEP_CHECKPOINTS:
            for ck in list(self._cp_keys):
                try:
                    await asyncio.to_thread(client2.remove_object, MINIO_BUCKET, ck)
                except Exception as e:
                    print(f"[logs] checkpoint remove failed for run {self.run_id}, {ck}: {e}")

        return {
            "size": self._size,
            "sha256": self._sha256.hexdigest(),
            "s3_bucket": s3_bucket,
            "s3_key": s3_key,
            "dropped_chunks": self._dropped,
        }
