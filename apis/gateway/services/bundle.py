# apis/gateway/services/bundle.py
"""
Bundle and environment extraction services.
"""
from __future__ import annotations

import base64
import io
import re
import zipfile
from typing import Any, Dict, List, Optional, Tuple


def parse_pyproject_toml(txt: str) -> Tuple[Optional[str], List[str], List[str]]:
    """
    Parse requires-python, dependencies, and pip_index_urls from a pyproject.toml.
    Handles [project] (PEP 621) and fallback to Poetry.

    Returns:
        Tuple of (requires_python_spec, dependencies, pip_index_urls)
    """
    data = {}
    try:
        try:
            import tomllib as _toml  # Python 3.11+
        except Exception:
            import tomli as _toml  # fallback
        data = _toml.loads(txt)
    except Exception:
        data = {}

    spec: Optional[str] = None
    deps: List[str] = []
    pip_index_urls: List[str] = []

    proj = data.get("project") or {}
    if "requires-python" in proj:
        spec = proj.get("requires-python")
    if proj.get("dependencies"):
        deps = list(proj["dependencies"])

    # Fallback to Poetry
    if not deps:
        tool = data.get("tool") or {}
        poetry = tool.get("poetry") or {}
        pd = poetry.get("dependencies") or {}
        for name, v in pd.items():
            if name.lower() == "python":
                if not spec and isinstance(v, str):
                    spec = v
                continue
            if isinstance(v, str):
                if v.startswith((">=", "<=", "==", "~=", ">", "<")):
                    deps.append(f"{name}{v}")
                else:
                    deps.append(f"{name}=={v}")
            elif isinstance(v, dict):
                ver = v.get("version")
                if ver:
                    if ver.startswith((">=", "<=", "==", "~=", ">", "<")):
                        deps.append(f"{name}{ver}")
                    else:
                        deps.append(f"{name}=={ver}")

    # Extract pip_index_urls from [tool.functory] section
    # This is used for PyTorch CUDA and other packages with custom indexes
    tool = data.get("tool") or {}
    functory = tool.get("functory") or {}
    if functory.get("pip_index_urls"):
        raw_urls = functory["pip_index_urls"]
        if isinstance(raw_urls, list):
            pip_index_urls = [str(u).strip() for u in raw_urls if u and str(u).strip()]
        elif isinstance(raw_urls, str):
            pip_index_urls = [raw_urls.strip()]

    return spec, deps, pip_index_urls


def extract_env_from_zip_b64(b64: str) -> Dict[str, Any]:
    """
    Open a ZIP bundle and extract:
      - pyproject.toml (raw text)
      - requires_python (spec)
      - python (exact version)
      - requirements / reqs
      - pip_index_urls (from [tool.functory] for PyTorch CUDA, etc.)
    Fallback to requirements.txt if no pyproject.
    """
    raw = base64.b64decode(b64)
    zf = zipfile.ZipFile(io.BytesIO(raw))

    # 1) pyproject.toml
    pypath = next((n for n in zf.namelist() if n.lower().endswith("pyproject.toml")), None)
    if pypath:
        pytext = zf.read(pypath).decode("utf-8", "ignore")
        spec, deps, pip_index_urls = parse_pyproject_toml(pytext)
        out: Dict[str, Any] = {"pyproject": pytext}
        if spec:
            out["requires_python"] = spec
            m = re.search(r"==\s*([0-9]+(?:\.[0-9]+){1,2})", spec)
            if m:
                out["python"] = m.group(1)
                out["pyver"] = out["python"]
        if deps:
            out["requirements"] = deps
            out["reqs"] = "\n".join(deps)
        # Include pip_index_urls for PyTorch CUDA and other custom indexes
        if pip_index_urls:
            out["pip_index_urls"] = pip_index_urls
        return out

    # 2) requirements.txt (fallback)
    reqpath = next((n for n in zf.namelist() if n.lower().endswith("requirements.txt")), None)
    if reqpath:
        reqtext = zf.read(reqpath).decode("utf-8", "ignore")
        deps = [ln.strip() for ln in reqtext.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        out = {"requirements_txt": reqtext}
        if deps:
            out["requirements"] = deps
            out["reqs"] = "\n".join(deps)
        return out

    return {}


def hydrate_env_from_bundle_zip_in_body(b: Dict[str, Any]) -> Dict[str, Any]:
    """
    If body has bundle_zip_b64 but no env info yet,
    inject pyproject/requirements/python/pip_index_urls from the ZIP.
    Never overwrite fields already provided by caller.
    """
    if not isinstance(b, dict) or "bundle_zip_b64" not in b:
        return b

    if any(k in b for k in ("pyproject", "requirements", "reqs", "requires_python", "python", "pyver", "pip_index_urls")):
        return b

    try:
        env = extract_env_from_zip_b64(b["bundle_zip_b64"])
        if env:
            nb = dict(b)
            for k, v in env.items():
                nb.setdefault(k, v)
            if "python" in nb and "pyver" not in nb:
                nb["pyver"] = nb["python"]
            return nb
    except Exception as e:
        print(f"[debug] env hydrate skipped: {e}")

    return b
