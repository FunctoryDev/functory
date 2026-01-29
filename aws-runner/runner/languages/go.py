from __future__ import annotations

import os
import shlex
from pathlib import Path

from ..config import cfg
from ..utils import run, ensure_dirs
from .. import s3ops

GOMODCACHE = os.getenv("GOMODCACHE", "/go/pkg/mod")


def prepare(job: dict) -> None:
    """
    Prépare l'environnement Go pour le job :
      1) Hydrate le cache de modules depuis un layer S3 (si dispo)
      2) Télécharge go.mod/go.sum depuis S3 si fournis
      3) go mod download
      4) Republie le cache dans S3 (latest.tar.gz)
    """
    ensure_dirs(cfg.workdir)

    # 1) Hydrate module cache
    layer_key = f"{cfg.prefix}/layers/go/{cfg.go_ver}/latest.tar.gz"
    local_layer = "/tmp/go-modcache.tar.gz"
    try:
        s3ops.download(layer_key, local_layer)
        run(
            f"mkdir -p {shlex.quote(GOMODCACHE)} && "
            f"tar -xzf {shlex.quote(local_layer)} -C {shlex.quote(GOMODCACHE)} --strip-components=1"
        )
        print(f"[go] Hydrated mod cache from {layer_key}")
    except Exception as e:
        print(f"[go] No existing layer: {e}")

    # 2) Download go.mod/go.sum if provided
    if job.get("gomod_s3_key"):
        s3ops.download(job["gomod_s3_key"], f"{cfg.workdir}/go.mod")
    if job.get("gosum_s3_key"):
        s3ops.download(job["gosum_s3_key"], f"{cfg.workdir}/go.sum")

    # 3) Resolve modules
    run("go mod download", cwd=cfg.workdir)

    # 4) Republish cache snapshot
    out_tar = "/tmp/go-modcache.tar.gz"
    run(f"tar -czf {shlex.quote(out_tar)} -C {shlex.quote(GOMODCACHE)} .")
    target = f"{cfg.prefix}/layers/go/{cfg.go_ver}/latest.tar.gz"
    s3ops.upload(out_tar, target, content_type="application/gzip")


def run_entry(job: dict) -> int:
    """
    Exécute le code Go. Si `entry` est ".", lance `go run .`,
    sinon lance `go run <entry>`.
    """
    entry = job.get("entry", ".")
    cmd = "go run ." if entry == "." else f"go run {shlex.quote(str(entry))}"
    code, out, err = run(cmd, cwd=cfg.workdir)
    print(out)
    print(err)
    return code
