from __future__ import annotations

import os
import tarfile  # kept for clarity, even if not used directly
from pathlib import Path

from ..config import cfg
from ..utils import run, ensure_dirs
from .. import s3ops


NODE_DIR = Path(cfg.workdir)


def prepare(job: dict) -> None:
    """Prepare Node.js environment:
    - hydrate node_modules from S3 layer if available
    - fetch package.json / package-lock.json from S3 if provided
    - run `npm ci --omit=dev`
    - republish node_modules back to S3 as latest.tar.gz
    """
    ensure_dirs(cfg.workdir)

    # Hydrate node_modules from existing S3 layer
    layer_key = f"{cfg.prefix}/layers/node/{cfg.node_ver}/latest.tar.gz"
    local_layer = "/tmp/node-layer.tar.gz"
    try:
        s3ops.download(layer_key, local_layer)
        run(f"tar -xzf {local_layer} -C {cfg.workdir}")
        print(f"[node] Hydrated node_modules from {layer_key}")
    except Exception as e:
        print(f"[node] No existing layer: {e}")

    # Copy package files from S3 if provided
    if job.get("package_json_s3_key"):
        s3ops.download(job["package_json_s3_key"], f"{cfg.workdir}/package.json")
    if job.get("package_lock_s3_key"):
        s3ops.download(job["package_lock_s3_key"], f"{cfg.workdir}/package-lock.json")

    # Install dependencies (production only)
    run("npm ci --omit=dev", cwd=cfg.workdir)

    # Republish node_modules layer
    out_tar = "/tmp/node-modules.tar.gz"
    run(f"tar -czf {out_tar} -C {cfg.workdir} node_modules")
    target = f"{cfg.prefix}/layers/node/{cfg.node_ver}/latest.tar.gz"
    s3ops.upload(out_tar, target, content_type="application/gzip")


def run_entry(job: dict) -> int:
    """Execute the job's Node entrypoint in the configured workdir."""
    entry = job.get("entry", "index.js")
    code, out, err = run(f"node {entry}", cwd=cfg.workdir)
    print(out)
    print(err)
    return code
