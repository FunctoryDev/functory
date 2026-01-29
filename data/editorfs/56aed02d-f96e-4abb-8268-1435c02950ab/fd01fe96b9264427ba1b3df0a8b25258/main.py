#!/usr/bin/env python3
# main.py

from pathlib import Path
from typing import Optional

def _file_size_bytes(path: Optional[str]) -> Optional[int]:
    """Retourne la taille en octets du fichier pointé par `path`, ou None si absent/vide."""
    if not path:
        return None
    p = Path(path)
    try:
        return p.stat().st_size
    except FileNotFoundError:
        return None
    except Exception as e:
        print(f"[warn] Impossible de lire la taille de {path}: {e}")
        return None

def _pretty_bytes(n: Optional[int]) -> str:
    if n is None:
        return "—"
    u = ["B", "KB", "MB", "GB", "TB"]
    v = float(n)
    i = 0
    while v >= 1024 and i < len(u) - 1:
        v /= 1024
        i += 1
    return f"{int(v)} {u[i]}" if i == 0 else f"{v:.1f} {u[i]}"

def main(upload: FilePath, upload2: FilePath, name: str = "World"):
    print("HelloOOOO", name)

    size_upload = _file_size_bytes(upload)
    size_upload2 = _file_size_bytes(upload2)

    # Log lisible dans la console
    print(f"[sizes] upload={_pretty_bytes(size_upload)} ; upload2={_pretty_bytes(size_upload2)}")

    return {
        "greeted": name,
        "upload_path": str(upload),
        "upload_bytes": size_upload,
        "upload_human": _pretty_bytes(size_upload),
        "upload2_path": str(upload2),
        "upload2_bytes": size_upload2,
        "upload2_human": _pretty_bytes(size_upload2),
    }
