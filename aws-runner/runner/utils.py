from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import sys
import time
from typing import Tuple


class RunError(RuntimeError):
    pass


def run(cmd: str, env: dict | None = None, cwd: str | None = None) -> Tuple[int, str, str]:
    """Execute a shell command and return (returncode, stdout, stderr)."""
    print("[cmd]", cmd)
    p = subprocess.Popen(
        cmd,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, **(env or {})},
        cwd=cwd,
    )
    out, err = p.communicate()
    so, se = out.decode(errors="ignore"), err.decode(errors="ignore")
    if p.returncode != 0 and se:
        # Mirror stderr to console for quick debugging
        print(se, file=sys.stderr)
    return p.returncode, so, se


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return sha256_bytes(f.read())


def ensure_dirs(*paths: str) -> None:
    for p in paths:
        os.makedirs(p, exist_ok=True)
