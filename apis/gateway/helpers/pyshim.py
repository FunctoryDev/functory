# apis/gateway/helpers/pyshim.py
"""
Python shim injection for FilePath class support.
"""
from __future__ import annotations

import base64
import io
import zipfile
from typing import Any, Dict, List, Optional


# Always add this at the top of main Python file(s) when absent
SHIM_FILEPATH = (
    "import sys\n"
    "import os\n"
    "from pathlib import Path\n\n"
    "class FilePath(os.PathLike):\n"
    "    def __init__(self, value):\n"
    "        if isinstance(value, FilePath):\n"
    "            self._path = value._path\n"
    "        elif isinstance(value, Path):\n"
    "            self._path = value\n"
    "        else:\n"
    "            self._path = Path(value)\n"
    "    def __fspath__(self):\n"
    "        return str(self._path)\n"
    "    def __str__(self):\n"
    "        return str(self._path)\n"
    "    def __getattr__(self, name):\n"
    "        return getattr(self._path, name)\n"
    "    sys.stdout.reconfigure(line_buffering=True)"
)


def _looks_python_filename(name: Optional[str]) -> bool:
    """Check if a filename looks like a Python file."""
    if not name:
        return False
    low = name.lower()
    return low.endswith(".py") or low.endswith("/main") or low.endswith("\\main")


def _is_mainish(name: Optional[str]) -> bool:
    """Check if a filename looks like a main.py file."""
    if not name:
        return False
    low = name.replace("\\", "/").lower()
    return low.endswith("main.py") or low.endswith("/main.py") or low == "main.py"


def _inject_shim_into_source(src: str) -> str:
    """Inject the FilePath shim into Python source code."""
    head = src[:400]
    if "class FilePath(" in head:
        return src
    return f"{SHIM_FILEPATH}\n\n{src}"


def _inject_shim_single_file(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handle common single-file shapes:
    { filename, content } or { filename, code }
    { main: { filename, content } }
    """
    candidate_keys = [
        ("filename", "content"),
        ("filename", "code"),
    ]

    for k_name, k_src in candidate_keys:
        name = body.get(k_name)
        src = body.get(k_src)
        if isinstance(src, str) and _looks_python_filename(str(name)):
            body[k_src] = _inject_shim_into_source(src)
            return body

    if isinstance(body.get("main"), dict):
        main = body["main"]
        for k_name, k_src in candidate_keys:
            name = main.get(k_name)
            src = main.get(k_src)
            if isinstance(src, str) and _looks_python_filename(str(name)):
                main[k_src] = _inject_shim_into_source(src)
                body["main"] = main
                return body

    return body


def _pick_bundle_targets(files: List[Dict[str, Any]], entry_hint: Optional[str]) -> List[int]:
    """
    Return indices of files to patch.
    Prefer explicit entrypoint, else main.py, else the first .py file.
    """
    if not files:
        return []

    hint = (entry_hint or "").strip()
    hint_norm = hint.replace("\\", "/").lower() if hint else ""

    def name_of(f: Dict[str, Any]) -> str:
        return str(f.get("path") or f.get("filename") or "")

    # 1) Explicit entrypoint match
    if hint_norm:
        for i, f in enumerate(files):
            nm = name_of(f).replace("\\", "/").lower()
            if nm == hint_norm or nm.endswith("/" + hint_norm):
                return [i]

    # 2) main.py
    mains = [i for i, f in enumerate(files) if _is_mainish(name_of(f))]
    if mains:
        return [mains[0]]

    # 3) First Python file
    pys = [i for i, f in enumerate(files) if _looks_python_filename(name_of(f))]
    if pys:
        return [pys[0]]

    return []


def _inject_shim_bundle(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handle bundle shapes like:
    { files: [{ path/filename, content/code }, ...], entrypoint? }
    { bundle: [...] }
    """
    files = None
    if isinstance(body.get("files"), list):
        files = body["files"]
    elif isinstance(body.get("bundle"), list):
        files = body["bundle"]

    if not isinstance(files, list):
        return body

    entry_hint = (
        body.get("entrypoint")
        or body.get("main_path")
        or body.get("main")
        or ""
    )

    targets = _pick_bundle_targets(files, entry_hint)
    if not targets:
        return body

    for idx in targets:
        f = files[idx]
        if isinstance(f.get("content"), str):
            f["content"] = _inject_shim_into_source(f["content"])
        elif isinstance(f.get("code"), str):
            f["code"] = _inject_shim_into_source(f["code"])
        files[idx] = f

    if "files" in body:
        body["files"] = files
    if "bundle" in body:
        body["bundle"] = files
    return body


def maybe_inject_pyshim(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Best-effort injection for both single-file and bundle payloads.
    Safe no-op if shapes don't match.
    """
    if not isinstance(body, dict):
        return body

    if isinstance(body.get("files"), list) or isinstance(body.get("bundle"), list):
        return _inject_shim_bundle(body)

    return _inject_shim_single_file(body)


def maybe_inject_pyshim_zip(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    If body contains a zipped bundle (bundle_zip_b64), patch the entrypoint .py
    by prefixing SHIM_FILEPATH (unless already present), then re-encode.
    """
    if not isinstance(body, dict) or "bundle_zip_b64" not in body:
        return body

    raw = base64.b64decode(body["bundle_zip_b64"])
    src_buf = io.BytesIO(raw)
    with zipfile.ZipFile(src_buf, "r") as zr:
        names = zr.namelist()
        hint = (body.get("entrypoint") or "main.py").lstrip("./")
        target = hint if hint in names else None
        if not target:
            mains = [n for n in names if n.lower().endswith("main.py")]
            target = mains[0] if mains else None
        if not target:
            pys = [n for n in names if n.lower().endswith(".py")]
            target = pys[0] if pys else None

        if not target:
            return body

        dst_buf = io.BytesIO()
        with zipfile.ZipFile(dst_buf, "w", compression=zipfile.ZIP_DEFLATED) as zw:
            for name in names:
                data = zr.read(name)
                if name == target:
                    try:
                        src_text = data.decode("utf-8", "ignore")
                    except Exception:
                        src_text = ""
                    patched = _inject_shim_into_source(src_text).encode("utf-8")
                    zw.writestr(name, patched)
                else:
                    zw.writestr(name, data)

    dst_buf.seek(0)
    body["bundle_zip_b64"] = base64.b64encode(dst_buf.read()).decode("ascii")
    body["entrypoint"] = target
    return body


def maybe_inject_pyshim_code(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    If the payload is single-file inline (field 'code'), prefix the source
    with the FilePath class (like for ZIP) - unless already present.
    """
    if not isinstance(body, dict):
        return body
    src = body.get("code")
    if not isinstance(src, str) or not src.strip():
        return body
    head = src[:400]
    if "class FilePath(" in head:
        return body
    body["code"] = _inject_shim_into_source(src)
    return body
