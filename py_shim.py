from __future__ import annotations
"""
Functory Python shim — PARITÉ AVEC LA ROUTE PREVIEW
---------------------------------------------------
Ce shim injecte exactement le même préambule (prélude) et le même wrapper
que la route que tu as montrée.

Points clés:
- Matérialisation stricte des fichiers: {file_b64|content_b64, filename} -> tmp file
  * Décodage tolérant à un éventuel prefixe "data:...;base64,"
  * Pas de DirectoryPath, pas d'import json (comme dans la route)
- Auto-wrap de main:
  * Si une def main(...) est détectée, elle est RENOMMÉE en __user_main(...)
    puis on injecte un wrapper main(*args, **kwargs) qui fait UNIQUEMENT
    kwargs = __sk__map_files(kwargs).
  * Sinon (aucune def main trouvée), on injecte un wrapper "mode souple" qui
    tente __user_main = main et wrappe de la même manière.
- Idempotent: si le préambule / wrapper sont déjà présents, on n'injecte pas
  une seconde fois. Si __user_main existe déjà, on ne renomme plus.
"""

import re
from typing import List

# ---------- PRÉLUDE EXACTEMENT COMME LA ROUTE --------------------------------
PY_UPLOAD_PRELUDE_WITH_FUTURE = '''# === Functory prelude: FilePath + file upload support ===
try:
    from pathlib import Path as FilePath  # type: ignore
except Exception:  # pragma: no cover
    class FilePath(str):  # type: ignore
        pass
import base64, os, tempfile

def __sk__mktemp_from_b64(obj):
    # obj: {"file_b64": "...", "filename": "x.csv", "mimetype": "..."} (ou "content_b64")
    if not isinstance(obj, dict):
        return obj
    b64 = obj.get("file_b64") or obj.get("content_b64")
    if not b64:
        return obj
    name = (obj.get("filename") or "upload.bin")
    suffix = os.path.splitext(name)[1] or ".bin"
    fd, path = tempfile.mkstemp(prefix="upload_", suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        try:
            f.write(base64.b64decode(b64))
        except Exception:
            # tolérant à un éventuel "data:...;base64," en tête
            if "," in b64:
                f.write(base64.b64decode(b64.split(",",1)[1]))
            else:
                raise
    return path

def __sk__map_files(v):
    if isinstance(v, dict):
        if ("file_b64" in v) or ("content_b64" in v):
            return __sk__mktemp_from_b64(v)
        return {k: __sk__map_files(v2) for k, v2 in v.items()}
    if isinstance(v, (list, tuple)):
        t = [__sk__map_files(x) for x in v]
        return type(v)(t) if not isinstance(v, list) else t
    return v
'''

# Variante sans la ligne "from __future__ import annotations"
PY_UPLOAD_PRELUDE_NO_FUTURE = PY_UPLOAD_PRELUDE_WITH_FUTURE.replace(
    'from __future__ import annotations\n', ''
)

# ---------- WRAPPERS EXACTEMENT COMME LA ROUTE --------------------------------
# Cas 1: on a renommé def main -> def __user_main
_ROUTE_WRAPPER_STRICT = '''# --- Wrapper injecté par Functory ---
def main(*args, **kwargs):
    kwargs = __sk__map_files(kwargs)
    return __user_main(*args, **kwargs)
'''

# Cas 2: aucune def main détectée — "mode souple"
_ROUTE_WRAPPER_SOFT = '''# --- Wrapper injecté par Functory (mode souple) ---
try:
    __user_main = main  # type: ignore  # si l'utilisateur a défini main()
    def main(*args, **kwargs):
        kwargs = __sk__map_files(kwargs)
        return __user_main(*args, **kwargs)
except Exception:
    pass
'''

# ---------- DÉTECTION / UTILS -------------------------------------------------
_SHEBANG_OR_ENCODING = re.compile(r"^(?:#!.*|#.*coding[:=].*)$", re.IGNORECASE)
_HAS_FUTURE_ANNOT = re.compile(r'^\s*from\s+__future__\s+import\s+annotations\b', re.MULTILINE)
_HAS_PRELUDE_MARK = re.compile(r"Functory prelude: FilePath \+ file upload support")
_HAS_WRAPPER_MARK = re.compile(r"Wrapper injecté par Functory")
_HAS_MAIN_DEF = re.compile(r'(?m)^\s*def\s+main\s*\(')
_HAS_USER_MAIN_DEF = re.compile(r'(?m)^\s*def\s+__user_main\s*\(')

_TRIPLE = ('"""', "'''")

def _skip_leading_header(lines: List[str]) -> int:
    """Retourne l'index d'injection après shebang/coding et docstring de module éventuelle."""
    i = 0
    # shebang / encoding
    while i < len(lines) and _SHEBANG_OR_ENCODING.match(lines[i]):
        i += 1
    # lignes vides
    j = i
    while j < len(lines) and lines[j].strip() == "":
        j += 1
    # docstring éventuelle
    if j < len(lines):
        line = lines[j].lstrip()
        for q in _TRIPLE:
            if line.startswith(q):
                end = j
                # docstring qui se ferme sur la même ligne
                if line.count(q) >= 2 and (not line.endswith(q) or len(line) > len(q)):
                    i = j + 1
                    break
                end += 1
                while end < len(lines):
                    if q in lines[end]:
                        i = end + 1
                        break
                    end += 1
                break
    return i

# ---------- INJECTION PRINCIPALE ---------------------------------------------
def ensure_py_marker_shim(code: str | None, *, add_auto_wrap: bool = True) -> str:
    """
    Injecte:
      - le préambule (matérialisation base64 -> fichier) identique à la route
      - le wrapper identique à la route (renommage def main -> __user_main + wrap)

    Idempotent:
      - Si le préambule existe déjà, on ne le réinjecte pas
      - Si le wrapper existe déjà, on ne le réinjecte pas
      - Si __user_main existe déjà, on ne renomme plus
    """
    src = (code or "").replace("\r\n", "\n")
    if not src.strip():
        # Code vide: seulement le préambule
        return (PY_UPLOAD_PRELUDE_WITH_FUTURE.strip() + "\n")

    # 1) Optionnel: renommer def main -> def __user_main, comme la route
    src_for_wrap = src
    if _HAS_MAIN_DEF.search(src) and not _HAS_USER_MAIN_DEF.search(src):
        # Remplacement strict (toutes les defs main en tête de ligne)
        src_for_wrap = re.sub(r'(?m)^\s*def\s+main\s*\(', 'def __user_main(', src)

    # 2) Déterminer où insérer le préambule
    lines = src_for_wrap.split("\n")
    insert_at = _skip_leading_header(lines)
    before, after = lines[:insert_at], lines[insert_at:]

    out_parts: List[str] = []

    # 3) Préambule (avec ou sans future)
    full_src_after = "\n".join(after)
    full_src = "\n".join(lines)
    if not _HAS_PRELUDE_MARK.search(full_src):
        prelude = PY_UPLOAD_PRELUDE_NO_FUTURE if _HAS_FUTURE_ANNOT.search(full_src) else PY_UPLOAD_PRELUDE_WITH_FUTURE
        out_parts.append("\n".join(["\n".join(before), prelude.strip(), ""]))
    else:
        out_parts.append("\n".join(before))

    # 4) Corps utilisateur (potentiellement avec __user_main)
    out_parts.append(full_src_after)

    # 5) Wrapper (identique à la route)
    final_src_so_far = "".join(out_parts)
    if add_auto_wrap and not _HAS_WRAPPER_MARK.search(final_src_so_far):
        if not final_src_so_far.endswith("\n"):
            final_src_so_far += "\n"
        if _HAS_USER_MAIN_DEF.search(final_src_so_far):
            final_src_so_far += _ROUTE_WRAPPER_STRICT
        else:
            final_src_so_far += _ROUTE_WRAPPER_SOFT
    return final_src_so_far

# Alias rétro-compat
PY_MARKER_SHIM = PY_UPLOAD_PRELUDE_WITH_FUTURE
