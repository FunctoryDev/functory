# services/log_filter.py
# Parité avec src/pages/editor/runUtils.js (filtrage & extraction côté front)
# - try_parse_json_relaxed / deep_parse_json
# - pick_function_return_from_final / extract_function_return*
# - is_likely_sse_dump / parse_sse_dump / strip_sse_syntax
# - pick_user_log (stream) / collapse_deps_in_logs (non-stream)
# - sse_to_user_log / normalize_logs_for_display
#
# Usage principal côté back:
#   from services.log_filter import normalize_logs_for_display, extract_function_return
#
# Note: Ce module n’a pas de dépendances FastAPI/DB.

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple, Union

# Active logs de debug si nécessaire (équiv. window.__DEBUG_SSE__)
DEBUG_SSE = False

def _log(*args):
    if DEBUG_SSE:
        print("[log_filter]", *args)

# -------------------- JSON utils --------------------

def try_parse_json_relaxed(s: Any) -> Optional[Any]:
    if s is None:
        return None
    txt = str(s)
    try:
        return json.loads(txt)
    except Exception:
        pass

    if '\\"' in txt or "\\n" in txt or "\\\\" in txt:
        try:
            unescaped = (
                txt.replace("\\\\", "\\")
                   .replace('\\"', '"')
                   .replace("\\n", "\n")
            )
            return json.loads(unescaped)
        except Exception:
            pass
    return None


def deep_parse_json(s: Any, depth: int = 0) -> Optional[Any]:
    if s is None:
        return None
    if depth > 3:
        return None
    txt = str(s)

    # 1) tentative directe
    try:
        v1 = json.loads(txt)
        if isinstance(v1, dict):
            return v1
        if isinstance(v1, str):
            v2 = deep_parse_json(v1, depth + 1)
            if isinstance(v2, dict):
                return v2
    except Exception:
        pass

    # 3) déséchappage léger puis re-tentative
    if ('\\"' in txt) or ("\\n" in txt) or ("\\\\" in txt):
        t = txt
        if t.startswith('"') and t.endswith('"'):
            t = t[1:-1]
        un = (
            t.replace("\\\\", "\\")
             .replace('\\"', '"')
             .replace("\\n", "\n")
        )
        try:
            v3 = json.loads(un)
            if isinstance(v3, dict):
                return v3
            if isinstance(v3, str):
                v4 = deep_parse_json(v3, depth + 1)
                if isinstance(v4, dict):
                    return v4
        except Exception:
            pass

    return None


# -------------------- Function return helpers --------------------

def pick_function_return_from_final(obj: Any) -> Optional[Any]:
    if not isinstance(obj, dict):
        return None
    return (
        obj.get("meta", {}).get("function_return")
        if isinstance(obj.get("meta"), dict) else None
    ) or (
        obj.get("raw", {}).get("function_return")
        if isinstance(obj.get("raw"), dict) else None
    ) or obj.get("function_return")


# -------------------- SSE helpers --------------------

_SSE_EVENT_LINE = re.compile(r"^\s*data\s*:\s*(.*)$", re.I)

def is_likely_sse_dump(t: Any = "") -> bool:
    s = str(t or "")
    lower = s.lower()
    return (
        re.search(r"(^|\n)\s*data\s*:\s*(\{|\[|\")", s, flags=re.I) is not None
        or re.search(r"(^|\n)\s*(id|event|retry)\s*:", s, flags=re.I) is not None
        or (": functory-sse" in lower)
        or ('"type": "event"' in s) or ('\\"type\\": \\"event\\"' in s)
        or ('"stage":' in s) or ('\\"stage\\":' in s)
    )


def parse_sse_dump(s: Any = "") -> Dict[str, List[Dict[str, Any]]]:
    events: List[Dict[str, Any]] = []
    finals: List[Dict[str, Any]] = []
    text = str(s or "").replace("\r\n", "\n")
    frames = text.split("\n\n")
    for frame in frames:
        lines = frame.split("\n")
        data_lines: List[str] = []
        for ln in lines:
            t = (ln or "").strip()
            if not t or t.startswith(":"):
                continue
            m = _SSE_EVENT_LINE.match(ln)
            if m:
                data_lines.append(m.group(1).lstrip())
        if not data_lines:
            continue
        joined = "\n".join(data_lines)
        parsed = try_parse_json_relaxed(joined)
        payload = deep_parse_json(parsed) if isinstance(parsed, str) else parsed
        if not isinstance(payload, dict):
            continue
        if payload.get("type") == "event" and payload.get("data") is not None:
            events.append(payload["data"])
        elif payload.get("type") == "final" and payload.get("data") is not None:
            finals.append(payload["data"])
    _log("parse_sse_dump:", {"events": len(events), "finals": len(finals)})
    return {"events": events, "finals": finals}


def strip_sse_syntax(s: Any = "") -> str:
    parsed = parse_sse_dump(s)
    chunks: List[str] = []
    for e in parsed["events"]:
        if isinstance(e, dict) and isinstance(e.get("msg"), str):
            chunks.append(e["msg"])
    for f in parsed["finals"]:
        if isinstance(f, dict):
            if isinstance(f.get("logs"), str) and f["logs"]:
                chunks.append(f["logs"])
            raw = f.get("raw") if isinstance(f.get("raw"), dict) else {}
            if isinstance(raw.get("stdout"), str) and raw["stdout"]:
                chunks.append(raw["stdout"])
            if isinstance(f.get("result_stdout"), str) and f["result_stdout"]:
                chunks.append(f["result_stdout"])
    if chunks:
        return "\n".join(chunks)

    # fallback: extraire tous les "data: ..."
    text = str(s or "").replace("\r\n", "\n")
    out: List[str] = []
    for ln in text.split("\n"):
        if not ln or ln.startswith(":"):
            continue
        if re.match(r"^\s*(id|event|retry)\s*:", ln, flags=re.I):
            continue
        m = _SSE_EVENT_LINE.match(ln)
        if m:
            out.append(m.group(1))
    return "\n".join(out)


# -------------------- Stream filtering (parité pickUserLog) --------------------

# Patterns “système” à drop (copiés de la version front)
_SYS_DROP_RE = re.compile(
    "|".join([
        r"^materialized\s+cache\s+hit\s*:\s*.*$",
        r"^file\s+markers\s+resolved\b.*$",
        r"^try\s+BASE\(sqsh\)\s*:.*$",
        r"^BASE\(sqsh\)(?:\s+fastpath.*)?$",
        r"^\[FUNC\s+DEBUG\]\b.*$",
        r"^The following argument was not expected: --clone$",
        r"^Run with --help for more information\.$",
        r"^To activate this environment, use:",
        r"^\s*micromamba activate\s",
        r"^Or to execute a single command in this environment, use:",
        r"^\s*micromamba run -p\s",
        r"^conda-forge\/(?:linux-[^\s]+|noarch)\s+Using cache$",
        r"^Pinned packages:\s*$",
        r"^Transaction\s*$",
        r"^\s*Prefix:\s",
        r"^\s*Updating specs:",
        r"^\s*Package\s+Version\s+Build\s+Channel\s+Size\s*$",
        r"^─+\s*$",
        r"^Install:\s*$",
        r"^Summary:\s*$",
        r"^\s*Install:\s*\d+\s+packages\s*$",
        r"^\s*Total download:",
        r"^Transaction starting$",
        r"^Linking\s",
        r"^Transaction finished$",
        r"^\[DEBUG\]\s+Forcing\s+publish_after_run",
        r"^job start", r"^tools check", r"^try EXACT", r"^EXACT",
        r"^received zip bundle", r"^success", r"^\[PREFLIGHT", r"^\[SQSH\]", r"^squashfuse", r"^Usage: squashfuse"
    ]),
    flags=re.I
)

_SYS_PREFIXES = [
    "call main:", "job start", "tools check", "try EXACT", "EXACT",
    "received zip bundle", "success", "[PREFLIGHT", "[SQSH]", "squashfuse", "Usage: squashfuse",
    "try BASE(sqsh)", "BASE(sqsh)", "[FUNC DEBUG]", "materialized cache hit", "file markers resolved"
]

_INSTALL_START_RE = re.compile(
    r"micromamba\s+(create|install)|^Transaction(?:\s|$)|^Updating specs:|\bpip\s+install\b|^Collecting\s+|^Linking\b|^conda-forge\/(?:linux-[^\s]+|noarch)\s+Using cache|^Pinned packages:",
    flags=re.I
)
_INSTALL_END_RE = re.compile(r"^call main:|^Running main\b|^Executing user code\b", flags=re.I)

def _evt_to_line(evt: Union[str, Dict[str, Any]]) -> str:
    if isinstance(evt, str):
        return evt
    if isinstance(evt, dict):
        for key in ("msg", "text", "line", "chunk", "data"):
            v = evt.get(key)
            if isinstance(v, str):
                return v
        try:
            return json.dumps(evt, ensure_ascii=False)
        except Exception:
            return str(evt)
    return ""


def pick_user_log(evt: Union[str, Dict[str, Any]], dep_state: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Filtrage streaming identique à pickUserLog côté front."""
    INSTALL_TIMEOUT_MS = 250
    now_ms = int(time.time() * 1000)

    if isinstance(evt, dict):
        stg = str(evt.get("stage", "")).lower()
        msg = str(evt.get("msg") or evt.get("text") or "").strip()
        if stg == "done" or re.match(r"^done\.?$", msg, flags=re.I):
            return None
        if re.match(r"^materialized\s+cache\s+hit\s*:", msg, flags=re.I):
            return None
        if re.match(r"^file\s+markers\s+resolved\b", msg, flags=re.I):
            return None

    line = _evt_to_line(evt)
    if not line:
        return None

    if "\n" in line:
        outs: List[str] = []
        for ln in re.split(r"\r?\n", line):
            if not ln:
                continue
            out = pick_user_log({"msg": ln}, dep_state)
            if out:
                outs.append(out)
        return "".join(outs) if outs else None

    dep = dep_state if dep_state is not None else {}
    dep["lastEvtAt"] = now_ms

    if re.search(r'"_sk_func_return"\s*:', line):
        return None

    if _SYS_DROP_RE.search(line):
        return None

    looks_like_install_start = (
        _INSTALL_START_RE.search(line) is not None
        or re.search(r"^Transaction(?:\s|$)", line, flags=re.I) is not None
        or re.search(r"\bpip\s+install\b", line, flags=re.I) is not None
        or re.search(r"^Collecting\s+", line, flags=re.I) is not None
        or re.search(r"^Linking\b", line, flags=re.I) is not None
        or re.search(r"^conda-forge\/(?:linux-[^\s]+|noarch)\s+Using cache", line, flags=re.I) is not None
        or re.search(r"^Pinned packages:", line, flags=re.I) is not None
    )
    looks_like_install_end = _INSTALL_END_RE.search(line) is not None

    if not dep.get("installing") and looks_like_install_start:
        dep["installing"] = True
        dep["started"] = True
        dep["installSince"] = now_ms
        if not dep.get("printedStart"):
            dep["printedStart"] = True
            return "Installing dependencies\n"
        return None

    if dep.get("installing") and looks_like_install_end:
        dep["installing"] = False
        dep["done"] = True
        if not dep.get("printedEnd"):
            dep["printedEnd"] = True
            return "Dependencies successfully installed\n"
        return None

    looks_like_install_noise = (
        looks_like_install_start
        or re.search(r"^Downloading\s+", line, flags=re.I) is not None
        or re.search(r"^Building\s+", line, flags=re.I) is not None
        or re.search(r"^Preparing\s+", line, flags=re.I) is not None
        or re.search(r"^Resolving\s+", line, flags=re.I) is not None
        or re.search(r"^Installing\s+", line, flags=re.I) is not None
        or re.search(r"^Added\s+", line, flags=re.I) is not None
        or re.search(r"^Using\s+", line, flags=re.I) is not None
    )

    if dep.get("installing"):
        timed_out = dep.get("installSince") and (now_ms - int(dep["installSince"]) > INSTALL_TIMEOUT_MS)
        if timed_out or (not looks_like_install_noise):
            dep["installing"] = False
            dep["done"] = True
            if not dep.get("printedEnd"):
                dep["printedEnd"] = True
                return "Dependencies successfully installed\n" + (line if line.endswith("\n") else line + "\n")
            return line if line.endswith("\n") else (line + "\n")
        return None

    for p in _SYS_PREFIXES:
        if line.startswith(p):
            return None

    if not line.endswith("\n"):
        line += "\n"
    return line


# -------------------- Non-stream compaction (parité collapseDepsInLogs) --------------------

_DROP_RE = _SYS_DROP_RE  # mêmes motifs

def collapse_deps_in_logs(text: Any = "") -> str:
    lines = str(text or "").splitlines()
    installing = False
    started = False
    done = False
    printed_start = False
    printed_end = False
    out: List[str] = []

    start_re = _INSTALL_START_RE
    end_re = _INSTALL_END_RE
    drop_re = _DROP_RE

    for ln in lines:
        if not ln:
            continue
        if re.search(r'"_sk_func_return"\s*:', ln):
            continue
        if drop_re.search(ln):
            continue
        if (not installing) and start_re.search(ln):
            started = True
            installing = True
            if not printed_start:
                out.append("Installing dependencies")
                printed_start = True
            continue
        if installing and end_re.search(ln):
            installing = False
            done = True
            if not printed_end:
                out.append("Dependencies successfully installed")
                printed_end = True
            continue
        if done and start_re.search(ln):
            installing = True
            continue
        if installing:
            continue
        out.append(ln)
    return "\n".join(out)


# -------------------- Function return extraction (parité front) --------------------

def extract_function_return_from_text(txt: Any = "") -> Optional[Any]:
    if not txt:
        return None
    s = str(txt)

    if is_likely_sse_dump(s):
        fr = extract_function_return_from_sse_dump(s)
        if fr is not None:
            return fr

    lines = s.splitlines()
    for i in range(len(lines) - 1, -1, -1):
        raw = lines[i].strip()
        if not raw:
            continue
        if ('"_sk_func_return"' not in raw) and ('\\"_sk_func_return\\"' not in raw):
            continue

        m = _SSE_EVENT_LINE.match(raw)
        candidate = m.group(1) if m else raw

        obj = deep_parse_json(candidate) or try_parse_json_relaxed(candidate)
        if isinstance(obj, dict) and ("_sk_func_return" in obj):
            _log("extract_function_return_from_text: hit (line/relaxed)")
            return obj["_sk_func_return"]

        idx_key = max(raw.rfind('"_sk_func_return"'), raw.rfind('\\"_sk_func_return\\"'))
        if idx_key != -1:
            brace_start = raw.find("{", idx_key)
            if brace_start != -1:
                depth = 0
                j = brace_start
                while j < len(raw):
                    if raw[j] == "{":
                        depth += 1
                    elif raw[j] == "}":
                        depth -= 1
                        if depth == 0:
                            j += 1
                            break
                    j += 1
                if depth == 0:
                    candidate_obj = raw[brace_start:j]
                    un = (
                        candidate_obj.replace("\\\\", "\\")
                                     .replace('\\"', '"')
                                     .replace("\\n", "\n")
                    )
                    try:
                        o = json.loads(f'{{"_sk_func_return": {un}}}')
                        if isinstance(o, dict) and o.get("_sk_func_return") is not None:
                            return o["_sk_func_return"]
                    except Exception:
                        pass

    blobs = re.findall(r"\{[\s\S]*?\}", s)
    for i in range(len(blobs) - 1, -1, -1):
        b = blobs[i]
        if ('"_sk_func_return"' not in b) and ('\\"_sk_func_return\\"' not in b):
            continue
        obj = deep_parse_json(b) or try_parse_json_relaxed(b)
        if isinstance(obj, dict) and ("_sk_func_return" in obj):
            _log("extract_function_return_from_text: hit (blob scan)")
            return obj["_sk_func_return"]

    return None


def extract_function_return_from_sse_dump(t: Any = "") -> Optional[Any]:
    parsed = parse_sse_dump(t)
    events, finals = parsed["events"], parsed["finals"]

    for i in range(len(finals) - 1, -1, -1):
        fr = pick_function_return_from_final(finals[i])
        if fr is not None:
            _log("extract_function_return_from_sse_dump: final.function_return found")
            return fr

    for i in range(len(finals) - 1, -1, -1):
        f = finals[i]
        text = ""
        if isinstance(f, dict):
            if isinstance(f.get("logs"), str) and f["logs"]:
                text = f["logs"]
            elif isinstance(f.get("raw"), dict) and isinstance(f["raw"].get("stdout"), str):
                text = f["raw"]["stdout"]
            elif isinstance(f.get("result_stdout"), str):
                text = f["result_stdout"]
        if text:
            fr = extract_function_return_from_text(text)
            if fr is not None:
                _log("extract_function_return_from_sse_dump: found in final.logs/stdout")
                return fr

    if events:
        buf: List[str] = []
        for e in events:
            if isinstance(e, dict):
                line = (
                    e.get("msg") if isinstance(e.get("msg"), str) else
                    e.get("stdout") if isinstance(e.get("stdout"), str) else
                    e.get("stderr") if isinstance(e.get("stderr"), str) else
                    e.get("text") if isinstance(e.get("text"), str) else
                    ""
                )
                if line:
                    buf.append(line)
        if buf:
            fr = extract_function_return_from_text("\n".join(buf))
            if fr is not None:
                _log("extract_function_return_from_sse_dump: found in events")
                return fr

    return None


def extract_function_return(val: Any) -> Optional[Any]:
    if val is None:
        return None

    if isinstance(val, dict):
        # artefact direct (_sk_file)
        if val.get("_sk_file") is not None:
            return val["_sk_file"]

        # s3file-like
        if val.get("_type") and (val.get("url") or val.get("presigned_url")):
            return val

        if "_sk_func_return" in val:
            return val["_sk_func_return"]

        from_final = pick_function_return_from_final(val)
        if from_final is not None:
            return from_final

        def _try_text(t: Any) -> Optional[Any]:
            if not t:
                return None
            tstr = str(t)
            if is_likely_sse_dump(tstr):
                fr = extract_function_return_from_sse_dump(tstr)
                if fr is not None:
                    return fr
            return extract_function_return_from_text(tstr)

        cand = (
            _try_text(val.get("result")) or
            _try_text(val.get("logs")) or
            _try_text((val.get("raw") or {}).get("stdout") if isinstance(val.get("raw"), dict) else None) or
            _try_text((val.get("raw") or {}).get("result_stdout") if isinstance(val.get("raw"), dict) else None)
        )
        if cand is not None:
            return cand
        return None

    if isinstance(val, str):
        if is_likely_sse_dump(val):
            from_sse = extract_function_return_from_sse_dump(val)
            if from_sse is not None:
                return from_sse
        from_text = extract_function_return_from_text(val)
        if from_text is not None:
            return from_text
        maybe_json = deep_parse_json(val) or try_parse_json_relaxed(val)
        if maybe_json is not None:
            return extract_function_return(maybe_json)

    return None


# -------------------- Unification d’affichage des logs --------------------

def sse_to_user_log(s: Any = "") -> str:
    parsed = parse_sse_dump(s)
    events, finals = parsed["events"], parsed["finals"]
    dep_state: Dict[str, Any] = {}
    out_chunks: List[str] = []

    for e in events:
        picked = pick_user_log(e, dep_state)
        if picked:
            out_chunks.append(picked)

    if not out_chunks and finals:
        for f in finals:
            if isinstance(f, dict):
                if isinstance(f.get("logs"), str) and f["logs"]:
                    out_chunks.append(f["logs"])
                elif isinstance(f.get("raw"), dict) and isinstance(f["raw"].get("stdout"), str):
                    out_chunks.append(f["raw"]["stdout"])
                elif isinstance(f.get("result_stdout"), str):
                    out_chunks.append(f["result_stdout"])

    out = "".join(out_chunks)
    if not out:
        return ""
    # supprimer les lignes contenant _sk_func_return
    filt = "\n".join([ln for ln in out.splitlines() if not re.search(r'"_sk_func_return"\s*:', ln)])
    return collapse_deps_in_logs(filt)


def normalize_logs_for_display(text: Any = "", strategy: str = "smart") -> str:
    s = str(text or "")
    if strategy == "smart":
        if is_likely_sse_dump(s):
            out = sse_to_user_log(s)
            if out:
                return out.strip()
            return collapse_deps_in_logs(strip_sse_syntax(s)).strip()
        return collapse_deps_in_logs(s).strip()

    if strategy == "raw":
        return s
    if strategy == "collapse-only":
        return collapse_deps_in_logs(s)
    return collapse_deps_in_logs(s).strip()
