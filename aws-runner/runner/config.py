from __future__ import annotations
import os


class Cfg:
    # Core AWS
    region = os.getenv("AWS_REGION", "eu-west-3")
    bucket = os.getenv("RUNNER_S3_BUCKET") or os.getenv("S3_BUCKET")
    prefix = os.getenv("RUNNER_S3_PREFIX") or os.getenv("S3_PREFIX", "aws-runner")

    # Layer locations
    py_ver = os.getenv("PYTHON_VERSION", "3.11")
    node_ver = os.getenv("NODE_VERSION", "20")
    go_ver = os.getenv("GO_VERSION", "1.22")

    # Runner paths
    workdir = os.getenv("RUNNER_WORKDIR", "/workspace")
    venv_dir = os.getenv("PY_VENV_DIR", "/opt/functory/venv")

    # Where layers are stored in S3
    def layer_key(self, lang: str, ver: str, name: str = "latest.tar.gz") -> str:
        return f"{self.prefix}/layers/{lang}/{ver}/{name}"


cfg = Cfg()
