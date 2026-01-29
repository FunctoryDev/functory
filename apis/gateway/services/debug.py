# apis/gateway/services/debug.py
"""
Debug helpers for gateway API.
"""
from __future__ import annotations

import base64
import io
import json
import zipfile
from typing import Any, Dict, List, Optional, Tuple


def shorten_text(txt: str, limit: int = 1000) -> str:
    """Shorten text to a limit with truncation indicator."""
    try:
        s = str(txt)
    except Exception:
        s = ""
    if len(s) <= limit:
        return s
    return s[:limit] + f"\n… [truncated, +{len(s)-limit} chars]"


def summarize_files_array(files: List[Dict], entry_hint: Optional[str]) -> Tuple[str, str]:
    """
    Summarize a files=[{path|filename, content|code}, ...] payload.
    Returns (summary_lines, entry_src_head).
    """
    names = []
    entry_src = ""
    entry = (entry_hint or "main.py").replace("\\", "/").lstrip("./").lower()

    def _name(f: Dict) -> str:
        return str(f.get("path") or f.get("filename") or "")

    for f in files:
        n = _name(f)
        if not n:
            continue
        sz = len(f.get("content") or f.get("code") or b"")
        names.append(f"{n} ({sz}B)")
    names_preview = ", ".join(names[:8]) + (", …" if len(names) > 8 else "")

    pick = None
    for f in files:
        nm = _name(f).replace("\\", "/").lower()
        if nm == entry or nm.endswith("/" + entry):
            pick = f
            break
    if pick is None:
        mains = [f for f in files if _name(f).lower().endswith("main.py")]
        pick = mains[0] if mains else None
    if pick is None:
        pys = [f for f in files if _name(f).lower().endswith(".py")]
        pick = pys[0] if pys else None

    if pick is not None:
        src = pick.get("content")
        if not isinstance(src, str):
            src = pick.get("code") if isinstance(pick.get("code"), str) else ""
        entry_src = shorten_text(src or "", 1200)

    lines = [
        f"files.count={len(files)}",
        f"files.list={names_preview or '(none)'}",
    ]
    return ("\n".join(lines), entry_src)


def summary_from_zip(b64: str, entry_hint: Optional[str]) -> Tuple[str, str]:
    """
    Summarize a bundle_zip_b64: file names, chosen entrypoint, head of entry code.
    """
    entry = (entry_hint or "main.py").lstrip("./")
    try:
        raw = base64.b64decode(b64)
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except Exception as e:
        return (f"zip: invalid ({e})", "")

    names = zf.namelist()
    names_preview = ", ".join(names[:10]) + (", …" if len(names) > 10 else "")
    if entry not in names:
        mains = [n for n in names if n.lower().endswith("main.py")]
        entry = mains[0] if mains else None
    if not entry:
        pys = [n for n in names if n.lower().endswith(".py")]
        entry = pys[0] if pys else None

    head = ""
    if entry:
        try:
            src = zf.read(entry).decode("utf-8", "ignore")
            head = shorten_text(src, 1200)
        except Exception:
            head = ""
    return (f"zip.count={len(names)}\nzip.list={names_preview}\nzip.entry={entry or '(none)'}", head)


def debug_print_submit_payload(body: Dict[str, Any], *, tag: str = "/gateway/submit") -> Dict[str, Any]:
    """
    Log a readable, short summary of what's being sent for execution.
    Returns the body (for chaining).
    """
    try:
        entry = (body.get("entrypoint") or body.get("main_path") or body.get("main") or "main.py")
        pyver = body.get("pyver") or body.get("python") or ""
        reqs = body.get("reqs") or body.get("requirements") or ""
        only_main = body.get("only_main")
        publish_mode = body.get("publish_mode")
        force_publish = body.get("force_publish")
        main_args = body.get("main_args")
        main_kwargs = body.get("main_kwargs")

        print(f"[debug] {tag} env: pyver={pyver} reqs=\"{reqs}\" publish_mode={publish_mode} force_publish={force_publish} only_main={only_main}")
        print(f"[debug] {tag} call: entrypoint={entry} main_args={main_args or []} main_kwargs={main_kwargs or {}}")

        if isinstance(body.get("files"), list):
            sumtxt, head = summarize_files_array(body["files"], entry)
            print(f"[debug] {tag} bundle:\n{sumtxt}")
            if head:
                print(f"[debug] {tag} entry.head:\n{head}")
        elif isinstance(body.get("code"), str):
            head = shorten_text(body["code"], 1200)
            print(f"[debug] {tag} inline.code entry={entry}\n{head}")
        elif isinstance(body.get("bundle_zip_b64"), str):
            sumtxt, head = summary_from_zip(body["bundle_zip_b64"], entry)
            print(f"[debug] {tag} bundle.zip:\n{sumtxt}")
            if head:
                print(f"[debug] {tag} zip.entry.head:\n{head}")
        else:
            mini = shorten_text(json.dumps(body, ensure_ascii=False) if isinstance(body, dict) else str(body), 4000)
            print(f"[debug] {tag} raw:\n{mini}")
    except Exception as e:
        print(f"[debug] {tag} (dump failed): {e}")

    return body
