from __future__ import annotations

from pathlib import Path

from ..config import cfg
from ..utils import run, sha256_bytes, ensure_dirs
from .. import s3ops

# Helper to locate site-packages inside the venv
SITE_PKGS = lambda: Path(cfg.venv_dir, "lib", f"python{cfg.py_ver[:4]}", "site-packages")


def prepare(job: dict) -> None:
    """Ensure Python runtime deps are ready in a venv, hydrate from S3 layer, then auto-install extras."""
    ensure_dirs(cfg.venv_dir)

    # Create venv if missing
    if not Path(cfg.venv_dir, "bin", "python").exists():
        run(f"python{cfg.py_ver} -m venv {cfg.venv_dir}")
    pip = str(Path(cfg.venv_dir, "bin", "pip"))

    # 1) Hydrate site-packages from S3 layer
    layer_key = f"{cfg.prefix}/layers/python/{cfg.py_ver}/latest.tar.gz"
    local_layer = "/tmp/python-layer.tar.gz"
    try:
        s3ops.download(layer_key, local_layer)
        run(f"tar -xzf {local_layer} -C {SITE_PKGS().parent}")
        print(f"[python] Hydrated layer from s3://{cfg.bucket}/{layer_key}")
    except Exception as e:
        print(f"[python] No existing layer or failed to hydrate: {e}")

    # 2) Install job deps
    req_txt_path: str | None = None
    if job.get("requirements_s3_key"):
        req_txt_path = "/tmp/requirements.txt"
        s3ops.download(job["requirements_s3_key"], req_txt_path)
    elif job.get("requirements_inline"):
        req_txt_path = "/tmp/requirements.txt"
        with open(req_txt_path, "w") as f:
            f.write("\n".join(job["requirements_inline"]))

    if req_txt_path:
        code, out, err = run(f"{pip} install --no-cache-dir -r {req_txt_path}")
        if code != 0:
            raise RuntimeError(f"pip install failed: {err}")

        # 3) Republish layer keyed by requirements hash (fast next runs)
        with open(req_txt_path, "rb") as f:
            req_hash = sha256_bytes(f.read())
        out_tar = f"/tmp/python-layer-{req_hash[:8]}.tar.gz"
        run(f"tar -czf {out_tar} -C {SITE_PKGS().parent} site-packages")
        target = f"{cfg.prefix}/layers/python/{cfg.py_ver}/by-req/{req_hash}.tar.gz"
        s3ops.upload(out_tar, target, content_type="application/gzip")
        # update the pointer
        latest = f"{cfg.prefix}/layers/python/{cfg.py_ver}/latest.txt"
        s3ops.put_text(latest, req_hash)
        # also refresh latest.tar.gz for convenience
        s3ops.upload(
            out_tar,
            f"{cfg.prefix}/layers/python/{cfg.py_ver}/latest.tar.gz",
            content_type="application/gzip",
        )
        print(f"[python] Republished layer: s3://{cfg.bucket}/{target}")


def run_entry(job: dict) -> int:
    """Run the provided entry point within the prepared venv."""
    py = str(Path(cfg.venv_dir, "bin", "python"))
    entry = job.get("entry", "main.py")
    cwd = job.get("workdir", cfg.workdir)
    code, out, err = run(f"{py} {entry}", cwd=cwd)
    print(out)
    print(err)
    return code
