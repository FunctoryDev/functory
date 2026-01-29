from __future__ import annotations

"""
JobSpec expected keys (examples):
  "entry": "main.py | index.js | .",
  "requirements_s3_key": "optional for python",
  "requirements_inline": ["numpy==1.26.4"],
  "package_json_s3_key": "optional for node",
  "package_lock_s3_key": "optional for node",
  "gomod_s3_key": "optional for go",
  "gosum_s3_key": "optional for go",
  "code_s3_key": "s3 key of an archive (.zip) with sources",
  "workdir": "/workspace",
  "outputs_s3_prefix": "aws-runner/outputs/<id>/"
"""

import argparse
import json
import os
from pathlib import Path

from .config import cfg
from .utils import run, ensure_dirs
from .s3ops import download, upload
from .languages import LANGS


def hydrate_code(job: dict) -> None:
    """Download and unzip the job code archive into the workdir (if provided)."""
    ensure_dirs(cfg.workdir)
    key = job.get("code_s3_key")
    if not key:
        return
    local_zip = "/tmp/job_code.zip"
    download(key, local_zip)
    run(f"unzip -o {local_zip} -d {cfg.workdir}")


def upload_outputs(job: dict) -> None:
    """Zip /workspace/output and upload it to S3 (if outputs_s3_prefix is set)."""
    out_prefix = job.get("outputs_s3_prefix")
    if not out_prefix:
        return

    # Naive strategy: zip the whole 'output' directory if it exists
    out_dir = Path(cfg.workdir, "output")
    if out_dir.exists():
        run("zip -r /tmp/output.zip output", cwd=cfg.workdir)
        upload(
            "/tmp/output.zip",
            out_prefix.rstrip("/") + "/output.zip",
            content_type="application/zip",
        )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True, help="Path to job spec JSON")
    ap.add_argument("--bucket", required=True, help="S3 bucket name")
    ap.add_argument("--prefix", required=True, help="S3 prefix root")
    args = ap.parse_args()

    os.environ["S3_BUCKET"] = args.bucket
    os.environ["S3_PREFIX"] = args.prefix

    with open(args.job) as f:
        job = json.load(f)

    lang = job.get("language", "python")
    impl = LANGS.get(lang)
    if not impl:
        raise RuntimeError(f"Unsupported language: {lang}")

    hydrate_code(job)
    impl.prepare(job)
    code = impl.run_entry(job)
    upload_outputs(job)

    print(f"[runner] exit code: {code}")
    return code


if __name__ == "__main__":
    import sys

    sys.exit(main())
