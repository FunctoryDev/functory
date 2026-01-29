# scripts/modal_cli.py
"""
Script de création d'environnements runtime Modal dynamiques - VERSION 4
Persistance complète des dépendances dans l'image pour cold start ultra-rapide

Points clés:
- TOUTES les dépendances sont installées lors du BUILD de l'image
- Aucune installation au runtime = démarrage instantané
- Support multi-langages avec précompilation/optimisation
- Cache intelligent basé sur le hash des dépendances

Langages supportés:
- Niveau 1 (priorité haute): Python, Go, Rust, Node.js, Julia
- Niveau 2 (niche/legacy): R, PHP, C/C++, Swift, Kotlin, Java, TypeScript
"""

import os
import sys
import json
import hashlib
import base64
import zipfile
import io
import re
import mimetypes
import subprocess
from typing import Any, Optional, Dict, List
from threading import Thread
import shlex

# --- Helpers de streaming temps réel ----------------------------------------
def _stream_cmd(cmd: list[str] | str, *, env: Optional[dict]=None, cwd: Optional[str]=None) -> int:
    """
    Exécute une commande en streamant stdout/stderr en temps réel.
    Retourne le code de sortie.
    """
    if isinstance(cmd, str):
        cmd = shlex.split(cmd)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        env=env or os.environ.copy(),
        cwd=cwd,
    )
    out_buf, err_buf = [], []
    def _pump(stream, sink, is_err=False):
        for line in iter(stream.readline, ""):
            sink.append(line)
            print(line, end="", flush=True) if not is_err else print(line, end="", flush=True, file=sys.stderr)
    t1 = Thread(target=_pump, args=(proc.stdout, out_buf, False), daemon=True)
    t2 = Thread(target=_pump, args=(proc.stderr, err_buf, True), daemon=True)
    t1.start(); t2.start()
    rc = proc.wait()
    t1.join(); t2.join()
    return rc

def _start_modal_app_logs(app_name: str, *, env: Optional[dict]=None, timestamps: bool=True) -> subprocess.Popen:
    """
    Lance `modal app logs <app_name>` en streaming dans le terminal courant.
    Retourne le Popen pour pouvoir le stopper ensuite.
    """
    args = ["modal", "app", "logs", app_name]
    if timestamps:
        args.append("--timestamps")
    return subprocess.Popen(args, env=env or os.environ.copy())

# Charge .env si présent
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Normalise les variables d'auth Modal
if not os.getenv("MODAL_TOKEN_ID") and os.getenv("MODAL_token_id"):
    os.environ["MODAL_TOKEN_ID"] = os.environ["MODAL_token_id"].strip('"\'')

if not os.getenv("MODAL_TOKEN_SECRET") and os.getenv("MODAL_token_secret"):
    os.environ["MODAL_TOKEN_SECRET"] = os.environ["MODAL_token_secret"].strip('"\'')

# Environnement Modal
env = os.getenv("FUNCTORY_MODAL_ENV") or os.getenv("MODAL_ENVIRONMENT") or "main"
os.environ["MODAL_ENVIRONMENT"] = env

import modal

# ============================================================================
# PYSHIM (FilePath detect + file resolution + _sk_file return)
# - Réutilise exactement la logique du client Ray (résolveur + S3 fallback)
# - A activer uniquement si `function="pkg.mod:fn"` est passé à run_in_runtime
# ============================================================================

# --- ENV attendus (si présents, ils sont propagés dans le container) :
# SK_SHIM_RESOLVER=http://host:8811/resolve
# SK_SHIM_API_KEY=xxxxx
# SK_MAX_DOWNLOAD_BYTES=0|<bytes>
# SK_MATERIAL_ROOT=/tmp/materialized     (par défaut)
# SK_RETURN_MAX_MB=32000                 (par défaut)

def _sanitize_rel(rel: str) -> str:
    rel = (rel or "").replace("\\", "/").lstrip("/")
    rel = re.sub(r"(\.\./|/\.{2,})", "", rel)
    parts = [re.sub(r"[^A-Za-z0-9._-]", "_", p) for p in rel.split("/") if p]
    return "/".join(parts)

def _materialize_target(material_root: str, logical: str) -> str:
    if logical.startswith("s3://"):
        m = re.match(r"^s3://([^/]+)/(.*)$", logical)
        if not m: raise ValueError(f"invalid s3 uri: {logical}")
        rel = f"{m.group(1)}/{_sanitize_rel(m.group(2))}"
    else:
        # logical roots: tmp/public/private
        top, _, rest = logical.partition("/")
        rel = f"{top}/{_sanitize_rel(rest)}" if rest else top
    dst = os.path.join(material_root, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    return dst

def _api_base() -> str:
    # Base URL de l’API pour fabriquer des URLs absolues depuis des chemins relatifs
    return (os.environ.get("SK_API_BASE")
            or os.environ.get("PUBLIC_BASE")
            or os.environ.get("FUNCTORY_API_BASE")
            or "").rstrip("/")

def _abs_url(u: str) -> str:
    u = (u or "").strip()
    if not u:
        return u
    if u.startswith(("http://", "https://")):
        return u
    base = _api_base()
    if not base:
        raise RuntimeError("Relative URL without SK_API_BASE/PUBLIC_BASE set")
    if not u.startswith("/"):
        u = "/" + u
    return base + u

def _http_json_get(url: str, params: Dict[str,str]|None=None, headers: Dict[str,str]|None=None) -> dict:
    import urllib.parse, urllib.request
    qs = "?" + urllib.parse.urlencode(params or {}) if params else ""
    req = urllib.request.Request(url + qs, method="GET")
    for k,v in (headers or {}).items(): req.add_header(k,v)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _download_url_to(dst_path: str, url: str, max_bytes: Optional[int], headers: Optional[Dict[str,str]] = None):
    import urllib.request
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    read_total = 0
    req = urllib.request.Request(url, method="GET")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=180) as r, open(dst_path, "wb") as f:
        while True:
            chunk = r.read(1024*1024)
            if not chunk: break
            f.write(chunk)
            read_total += len(chunk)
            if max_bytes is not None and read_total > max_bytes:
                raise RuntimeError(f"download exceeds SK_MAX_DOWNLOAD_BYTES ({max_bytes} bytes)")
    return dst_path

def _s3_download(s3_uri: str, dst_path: str) -> bool:
    # boto3 preferred; fallback to aws cli if present
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
        m = re.match(r"^s3://([^/]+)/(.+)$", s3_uri)
        if not m: raise ValueError(f"invalid s3 uri: {s3_uri}")
        bucket, key = m.group(1), m.group(2)
        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        s3 = boto3.client("s3")
        s3.download_file(Bucket=bucket, Key=key, Filename=dst_path)
        return True
    except Exception:
        pass
    try:
        rc = subprocess.run(["aws","s3","cp", s3_uri, dst_path], capture_output=True, text=True)
        return rc.returncode == 0
    except Exception:
        return False

def _resolve_via_resolver(logical: str) -> str:
    resolver = os.environ.get("SK_SHIM_RESOLVER","").strip()
    if not resolver:
        raise RuntimeError("resolver not configured (SK_SHIM_RESOLVER empty)")
    headers = {}
    key = os.environ.get("SK_SHIM_API_KEY","").strip()
    if key:
        headers["X-API-Key"] = key
        headers["Authorization"] = f"Bearer {key}"
    mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
    dst = _materialize_target(mat_root, logical)
    data = _http_json_get(resolver, params={"path": logical}, headers=headers)
    lp = (data.get("local_path") or "").strip()
    if lp:
        if not os.path.exists(dst):
            try:
                os.link(lp, dst)
            except Exception:
                try: os.symlink(lp, dst)
                except Exception: subprocess.run(["/bin/cp","-f",lp,dst])
        return dst
    url = (data.get("url") or "").strip()
    if url:
        if os.path.exists(dst): return dst
        maxb = int(os.environ.get("SK_MAX_DOWNLOAD_BYTES","0") or "0") or None
        _download_url_to(dst, url, maxb, headers=None)
        return dst
    raise RuntimeError("resolver returned neither local_path nor url")

def _resolve_file_marker(marker):
    # Strings
    if isinstance(marker, str):
        s = marker.strip()
        # a) URL absolue ou relative → télécharge
        if s.startswith(("http://","https://")) or s.startswith("/"):
            url = _abs_url(s)
            mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
            from urllib.parse import urlparse
            pu = urlparse(url)
            rel = f"url/{pu.netloc}{pu.path}"
            dst = _materialize_target(mat_root, rel)
            if os.path.exists(dst): return dst
            api_key = (os.environ.get("SK_SHIM_API_KEY") or "").strip()
            headers = {}
            if api_key:
                headers["X-API-Key"] = api_key
                headers["Authorization"] = f"Bearer {api_key}"
            maxb = int(os.environ.get("SK_MAX_DOWNLOAD_BYTES","0") or "0") or None
            _download_url_to(dst, url, maxb, headers=headers)
            return dst

        # b) fid:<uuid> → /files/{fid}/download (auth requise)
        if s.startswith(("fid:","file_id:","file:")):
            fid = s.split(":",1)[1].strip()
            base = _api_base()
            if not base:
                raise RuntimeError("fid: requires SK_API_BASE/PUBLIC_BASE")
            api_key = (os.environ.get("SK_SHIM_API_KEY") or "").strip()
            if not api_key:
                raise RuntimeError("fid: requires SK_SHIM_API_KEY for /files/.../download")
            dl_meta = _http_json_get(
                base + f"/files/{fid}/download",
                params={"disposition":"attachment"},
                headers={"X-API-Key": api_key, "Authorization": f"Bearer {api_key}"}
            )
            url = _abs_url(dl_meta.get("url",""))
            mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
            dst = _materialize_target(mat_root, f"fid/{fid}")
            if os.path.exists(dst): return dst
            maxb = int(os.environ.get("SK_MAX_DOWNLOAD_BYTES","0") or "0") or None
            _download_url_to(
                dst, url, maxb,
                headers={"X-API-Key": api_key, "Authorization": f"Bearer {api_key}"}
            )
            return dst

        # c) dl:<token> → /dl/{token}/content (public, pas de header)
        if s.startswith("dl:"):
            token = s.split(":",1)[1].strip()
            url = _abs_url(f"/dl/{token}/content")
            mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
            dst = _materialize_target(mat_root, f"dl/{token}")
            if os.path.exists(dst): return dst
            maxb = int(os.environ.get("SK_MAX_DOWNLOAD_BYTES","0") or "0") or None
            _download_url_to(dst, url, maxb, headers=None)
            return dst

        # d) chemins logiques existants (tmp/public/private/s3)
        if s.startswith(("tmp/","public/","private/")):
            return _resolve_via_resolver(s)
        if s.startswith("skpath:"):
            return s[len("skpath:"):]
        if s.startswith("s3://"):
            mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
            dst = _materialize_target(mat_root, s)
            if os.path.exists(dst): return dst
            ok = _s3_download(s, dst)
            if not ok: raise RuntimeError(f"s3 download failed: {s}")
            return dst
        return s

    # Dicts
    if isinstance(marker, dict):
        # Support _type=FilePath (interop)
        try:
            if (marker.get("_type","") or "").lower() == "filepath" and "path" in marker:
                return _resolve_file_marker(str(marker["path"]))
        except Exception:
            pass

        kind = (marker.get("kind") or "").lower().strip()

        if kind in ("tmp","public","private"):
            sub = str(marker.get("path") or "").lstrip("/")
            return _resolve_via_resolver(f"{kind}/{sub}" if sub else kind)

        if kind == "path":
            return str(marker.get("path") or "")

        if kind == "s3":
            uri = str(marker.get("url") or "")
            if not uri.startswith("s3://"):
                raise ValueError("kind=s3 expects s3:// url")
            mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
            dst = _materialize_target(mat_root, uri)
            if os.path.exists(dst): return dst
            ok = _s3_download(uri, dst)
            if not ok: raise RuntimeError(f"s3 download failed: {uri}")
            return dst

        if kind == "url":
            url = _abs_url(str(marker.get("url") or ""))
            hdrs = marker.get("headers") or {}
            if "X-API-Key" not in hdrs and os.environ.get("SK_SHIM_API_KEY"):
                api_key = os.environ["SK_SHIM_API_KEY"].strip()
                hdrs["X-API-Key"] = api_key
                hdrs.setdefault("Authorization", f"Bearer {api_key}")
            mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
            from urllib.parse import urlparse
            pu = urlparse(url)
            rel = f"url/{pu.netloc}{pu.path}"
            dst = _materialize_target(mat_root, rel)
            if os.path.exists(dst): return dst
            maxb = int(os.environ.get("SK_MAX_DOWNLOAD_BYTES","0") or "0") or None
            _download_url_to(dst, url, maxb, headers=hdrs)
            return dst

        if kind in ("fid","file_id","file"):
            fid = str(marker.get("id") or marker.get("file_id") or marker.get("fid") or "").strip()
            if not fid:
                raise ValueError("kind=fid expects 'id'")
            api_key = (os.environ.get("SK_SHIM_API_KEY") or "").strip()
            if not api_key:
                raise RuntimeError("kind=fid requires SK_SHIM_API_KEY for /files/.../download")
            base = _api_base()
            if not base:
                raise RuntimeError("kind=fid requires SK_API_BASE/PUBLIC_BASE")
            dl_meta = _http_json_get(
                base + f"/files/{fid}/download",
                params={"disposition":"attachment"},
                headers={"X-API-Key": api_key, "Authorization": f"Bearer {api_key}"}
            )
            url = _abs_url(dl_meta.get("url",""))
            mat_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
            dst = _materialize_target(mat_root, f"fid/{fid}")
            if os.path.exists(dst): return dst
            maxb = int(os.environ.get("SK_MAX_DOWNLOAD_BYTES","0") or "0") or None
            _download_url_to(
                dst, url, maxb,
                headers={"X-API-Key": api_key, "Authorization": f"Bearer {api_key}"}
            )
            return dst

    return marker

def resolve_file_args(args_list, kwargs_map):
    def walk(x):
        if isinstance(x,(list,tuple)): return type(x)(walk(v) for v in x)
        if isinstance(x,dict):
            # heuristique : si 'kind' présent OU _type=FilePath, tente résolution directe
            if "kind" in x or (x.get("_type","").lower()=="filepath"):
                try: return _resolve_file_marker(x)
                except Exception: pass
            return {k:walk(v) for k,v in x.items()}
        if isinstance(x,str) and (
            x.startswith(("tmp/","public/","private/","s3://","skpath:"))
        ):
            return _resolve_file_marker(x)
        return x
    return walk(args_list), walk(kwargs_map)

def build_pyshim() -> str:
    # Petit shim auto-contenu exécuté via "python -c"
    return r"""
import os,sys,json,inspect,base64,hashlib,mimetypes,runpy,importlib
from pathlib import Path
cfg=json.loads(sys.argv[1]) if len(sys.argv)>1 else {"args":[],"kwargs":{}}
args,kwargs=cfg.get("args",[]),cfg.get("kwargs",{})
mod=os.environ["FUNCTORY_FUNC_MOD"]; fn_name=os.environ.get("FUNCTORY_FUNC_NAME","main")
MAX_MB=int(os.environ.get("SK_RETURN_MAX_MB","32000")); MAX_INLINE=MAX_MB*1024*1024
def _should_cast(ann, fp_cls):
  try:
    if ann is inspect._empty or fp_cls is None: return False
    if ann is fp_cls or getattr(ann,"__name__",None)=="FilePath": return True
    if "FilePath" in str(ann): return True
    for sub in (getattr(ann,"__args__",()) or ()):
      if sub is fp_cls or getattr(sub,"__name__",None)=="FilePath" or "FilePath" in str(sub): return True
  except Exception: pass
  return False
def _apply_fp(fn, fp_cls, a, k):
  try:
    sig=inspect.signature(fn); ba=sig.bind_partial(*a,**k)
    for name,param in sig.parameters.items():
      if name in ba.arguments and _should_cast(param.annotation, fp_cls):
        v=ba.arguments[name]
        if not isinstance(v,(fp_cls,Path)):
          try: ba.arguments[name]=fp_cls(v)
          except Exception: pass
    return list(ba.args), dict(ba.kwargs)
  except Exception: return a,k
def _try_pack_file(v):
  p=None
  if isinstance(v,Path): p=str(v)
  elif isinstance(v,str): p=v
  if not p or not os.path.isfile(p): return None
  size=os.path.getsize(p); name=os.path.basename(p)
  if size>MAX_INLINE:
    with open(p,"rb") as f: head=f.read(1024*1024)
    sha_head=hashlib.sha256(head).hexdigest()
    return {"_sk_file_ref":{"name":name,"size":size,"source_path":p,"sha256_head":sha_head}}
  data=open(p,"rb").read()
  sha=hashlib.sha256(data).hexdigest()
  ctype=mimetypes.guess_type(name)[0] or "application/octet-stream"
  return {"_sk_file":{"name":name,"size":len(data),"sha256":sha,"content_b64":base64.b64encode(data).decode("ascii"),"source_path":p,"content_type":ctype}}
def _pack(x):
  r=_try_pack_file(x)
  if r is not None: return r
  if isinstance(x,(list,tuple)): return [_pack(v) for v in x]
  if isinstance(x,dict):
    if "_sk_file" in x or "_sk_file_ref" in x: return x
    try:
      if x.get("_type","").lower()=="filepath" and "path" in x:
        r=_try_pack_file(x["path"])
        if r is not None: return r
    except Exception: pass
    return {k:_pack(v) for k,v in x.items()}
  return x
def _load_and_call(mod, fn_name, a, k):
  try:
    m=importlib.import_module(mod); fn=getattr(m,fn_name,None)
    if not callable(fn): raise AttributeError("function not found")
    FP=getattr(m,"FilePath",None)
    if FP is not None: a,k=_apply_fp(fn,FP,a,k)
    return fn(*a,**k)
  except ModuleNotFoundError:
    path=mod if mod.endswith(".py") else mod+".py"
    if not os.path.exists(path): raise
    ns=runpy.run_path(path, run_name="__main__"); fn=ns.get(fn_name)
    if not callable(fn): raise
    FP=ns.get("FilePath")
    if FP is not None: a,k=_apply_fp(fn,FP,a,k)
    return fn(*a,**k)
  except AttributeError:
    path=mod if mod.endswith(".py") else mod+".py"
    if not os.path.exists(path): raise
    ns=runpy.run_path(path, run_name="__main__"); fn=ns.get(fn_name)
    if not callable(fn): raise
    FP=ns.get("FilePath")
    if FP is not None: a,k=_apply_fp(fn,FP,a,k)
    return fn(*a,**k)
ret=_load_and_call(mod, fn_name, args, kwargs)
ret=_pack(ret)
print(json.dumps({"_sk_func_return":ret}, ensure_ascii=False, default=str), flush=True)
"""

def parse_sk_return(stdout: str):
    for line in reversed((stdout or "").splitlines()):
        try:
            obj = json.loads(line.strip())
            if isinstance(obj, dict) and "_sk_func_return" in obj:
                return obj["_sk_func_return"]
        except Exception:
            continue
    return None


# ============================================================================
# CONFIGURATION DES LANGAGES AVEC PERSISTANCE
# ============================================================================

LANGUAGE_CONFIG = {
    # Niveau 1: Langages prioritaires avec compilation/optimisation
    "python": {
        "level": 1,
        "image_base": "python:{version}-slim",
        "execution_mode": "native",
        "file_extension": ".py",
        "runner_command": "python",
        "deps_installer": "pip",
        "persist_deps": True,  # Les dépendances Python sont dans l'image
    },
    "go": {
        "level": 1,
        "image_base": "golang:{version}-bookworm",
        "execution_mode": "compiled",
        "file_extension": ".go",
        "compile_command": "go build -o /tmp/main {file}",
        "runner_command": "/tmp/main",
        "deps_installer": "go",
        "persist_deps": True,  # go.mod/go.sum dans l'image
    },
    "rust": {
        "level": 1,
        "image_base": "rust:{version}-slim",
        "execution_mode": "compiled",
        "file_extension": ".rs",
        "compile_command": "rustc -O -o /tmp/main {file}",
        "runner_command": "/tmp/main",
        "deps_installer": "cargo",
        "persist_deps": True,  # Cargo.toml dans l'image
    },
    "node": {
        "level": 1,
        "image_base": "node:{version}-slim",
        "execution_mode": "native",
        "file_extension": ".js",
        "runner_command": "node",
        "deps_installer": "npm",
        "persist_deps": True,  # node_modules dans l'image
    },
    "julia": {
        "level": 1,
        "image_base": "julia:{version}",
        "execution_mode": "precompiled",
        "file_extension": ".jl",
        "runner_command": "julia",
        "deps_installer": "pkg",
        "persist_deps": True,  # Packages Julia précompilés dans l'image
        "precompile_commands": [
            "julia -e 'using Pkg; Pkg.add(\"PackageCompiler\")'",
            "julia -e 'using Pkg; Pkg.precompile()'",
        ],
    },
    
    # Niveau 2: Langages de niche avec support basique ou optimisé
    "r": {
        "level": 2,
        "image_base": "r-base:{version}",
        "execution_mode": "native",
        "file_extension": ".R",
        "runner_command": "Rscript",
        "deps_installer": "cran",
        "persist_deps": True,  # Packages R dans l'image
    },
    "php": {
        "level": 2,
        "image_base": "php:{version}-cli",
        "execution_mode": "native",
        "file_extension": ".php",
        "runner_command": "php",
        "deps_installer": "composer",
        "persist_deps": True,  # vendor/ dans l'image
        "setup_commands": [
            "curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer",
        ],
    },
    "c": {
        "level": 2,
        "image_base": "gcc:latest",
        "execution_mode": "compiled",
        "file_extension": ".c",
        "compile_command": "gcc -O3 -static -o /tmp/main {file} -lm",
        "runner_command": "/tmp/main",
        "deps_installer": "apt",  # Libs système uniquement
        "persist_deps": True,
    },
    "cpp": {
        "level": 2,
        "image_base": "gcc:latest",
        "execution_mode": "compiled",
        "file_extension": ".cpp",
        "compile_command": "g++ -O3 -static -o /tmp/main {file}",
        "runner_command": "/tmp/main",
        "deps_installer": "apt",
        "persist_deps": True,
    },
    "swift": {
        "level": 2,
        "image_base": "swift:{version}-slim",
        "execution_mode": "compiled",
        "file_extension": ".swift",
        "compile_command": "swiftc -O -o /tmp/main {file}",
        "runner_command": "/tmp/main",
        "deps_installer": "spm",  # Swift Package Manager
        "persist_deps": True,
    },
    "kotlin": {
        "level": 2,
        "image_base": "openjdk:17-slim",
        "execution_mode": "jvm",
        "file_extension": ".kt",
        "setup_commands": [
            "apt-get update && apt-get install -y wget unzip",
            "wget -q https://github.com/JetBrains/kotlin/releases/download/v1.9.22/kotlin-compiler-1.9.22.zip",
            "unzip -q kotlin-compiler-1.9.22.zip -d /opt",
            "ln -s /opt/kotlinc/bin/kotlinc /usr/local/bin/kotlinc",
            "ln -s /opt/kotlinc/bin/kotlin /usr/local/bin/kotlin",
            "rm kotlin-compiler-1.9.22.zip",
        ],
        "compile_command": "kotlinc {file} -include-runtime -d /tmp/main.jar",
        "runner_command": "java -jar /tmp/main.jar",
        "deps_installer": "gradle",
        "persist_deps": True,
    },
    "java": {
        "level": 2,
        "image_base": "openjdk:{version}-slim",
        "execution_mode": "jvm",
        "file_extension": ".java",
        "compile_command": "javac -d /tmp {file} && cd /tmp && jar cfe main.jar Main *.class",
        "runner_command": "java -jar /tmp/main.jar",
        "deps_installer": "maven",
        "persist_deps": True,
    },
    "typescript": {
        "level": 2,
        "image_base": "node:{version}-slim",
        "execution_mode": "transpiled",
        "file_extension": ".ts",
        "setup_commands": [
            "npm install -g typescript @types/node",
        ],
        "compile_command": "tsc --outDir /tmp {file}",
        "runner_command": "node /tmp/*.js",
        "deps_installer": "npm",
        "persist_deps": True,
    },
}


# ============================================================================
# HELPERS DE NORMALISATION
# ============================================================================

def _norm_dep_item(x: Any) -> dict:
    """Normalise un item de dépendance."""
    if isinstance(x, dict):
        name = str(x.get("name", "")).strip()
        ver = (None if x.get("version") in (None, "", "null") else str(x.get("version")).strip())
        return {"name": name, "version": ver}
    if isinstance(x, str):
        s = x.strip()
        if "==" in s or "@" in s:
            sep = "==" if "==" in s else "@"
            n, v = s.split(sep, 1)
            return {"name": n.strip(), "version": v.strip()}
        return {"name": s, "version": None}
    return {"name": str(x), "version": None}


def _norm_dep_list(xs: Any) -> list[dict]:
    """Normalise et trie une liste de dépendances."""
    arr = xs if isinstance(xs, list) else []
    norm = [_norm_dep_item(x) for x in arr]
    norm.sort(key=lambda d: (d.get("name", ""), d.get("version") is None, d.get("version") or ""))
    return norm


def compute_runtime_env_hash(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
) -> str:
    """
    SHA-256 sur JSON trié du quadruplet.
    Le hash change si QUOI QUE CE SOIT change (lang, version, deps).
    """
    payload = {
        "lang": str(lang).strip().lower(),
        "lang_version": str(lang_version).strip(),
        "deps_lang": _norm_dep_list(deps_lang or []),
        "deps_cli": _norm_dep_list(deps_cli or []),
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


# ============================================================================
# CONSTRUCTION DES COMMANDES D'INSTALLATION PERSISTANTE
# ============================================================================

def build_persistent_deps_commands(lang: str, deps_lang: List[Dict], config: Dict) -> List[str]:
    """
    Génère les commandes pour installer ET persister les dépendances dans l'image.
    Tout est installé au BUILD time, rien au runtime.
    """
    commands = []
    
    if not deps_lang:
        return commands
    
    installer = config.get("deps_installer", "")
    
    if lang == "python":
        # Python: pip install directement dans l'image
        packages = []
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                packages.append(f"{name}=={version}" if version else name)
        if packages:
            pkg_list = " ".join(packages)
            commands.append(f"pip install --no-cache-dir {pkg_list}")
            # Précompile les modules Python pour accélération
            commands.append("python -m compileall -q /usr/local/lib/python*/")
    
    elif lang == "node" or lang == "typescript":
        # Node.js: package.json et node_modules dans /app, cwd conservé par 'cd && ...' à chaque couche
        commands.append("mkdir -p /app && cd /app && npm init -y")
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                pkg = f"{name}@{version}" if version else name
                commands.append(f"cd /app && npm install {pkg}")
        # Nettoie le cache npm mais garde node_modules
        commands.append("npm cache clean --force")
    
    elif lang == "go":
        # Go: go.mod en /app et cache modules
        commands.append("mkdir -p /app && cd /app && go mod init app || true")
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                pkg = f"{name}@v{version}" if version else f"{name}@latest"
                commands.append(f"cd /app && go get {pkg}")
        # go mod download pour tout mettre en cache
        commands.append("cd /app && go mod download")
    
    elif lang == "rust":
        # Rust: crée un projet Cargo et installe les crates
        commands.append("mkdir -p /app && cd /app && cargo init --name app --vcs none || true")
        commands.append("bash -lc \"grep -q '^\\[dependencies\\]' /app/Cargo.toml || echo '[dependencies]' >> /app/Cargo.toml\"")
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                ver_str = f'"{version}"' if version else '"*"'
                # Ajoute la ligne de dépendance si absente
                commands.append(
                    f"bash -lc \"grep -q '^ {name} ' /app/Cargo.toml || echo '{name} = {ver_str}' >> /app/Cargo.toml\""
                )
        # cargo build pour télécharger et compiler les dépendances
        commands.append("cd /app && cargo build --release")
    
    elif lang == "julia":
        # Julia: distinguer stdlibs et packages registrés
        stdlibs = {
            "LinearAlgebra", "Statistics", "Random", "SparseArrays",
            "DelimitedFiles", "Dates", "Printf"
        }
        to_add, to_use = [], []
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            if not name:
                continue
            (to_use if name in stdlibs else to_add).append(name)
        if to_add:
            pkg_list = ", ".join(f'"{n}"' for n in to_add)
            commands.append(f'julia -e "using Pkg; Pkg.add([{pkg_list}]); Pkg.precompile()"')
        for name in to_use:
            commands.append(f'julia -e "using {name}"')
    
    elif lang == "r":
        # R: installe les packages dans l'image
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            if name:
                # Installe avec toutes les dépendances
                commands.append(
                    f'R -e "install.packages(\'{name}\', ' +
                    'repos=\'https://cloud.r-project.org/\', ' +
                    'dependencies=TRUE)"'
                )
                # Charge le package pour forcer la compilation
                commands.append(f'R -e "library({name})"')
    
    elif lang == "php":
        # PHP: utilise Composer pour installer dans vendor/
        if deps_lang:
            commands.append("mkdir -p /app && cd /app")
            commands.append("composer init --no-interaction")
            for dep in deps_lang:
                name = dep.get("name", "").strip()
                version = dep.get("version")
                if name:
                    pkg = f"{name}:{version}" if version else name
                    commands.append(f"cd /app && composer require {pkg} --no-interaction")
            # Optimise l'autoloader pour la production
            commands.append("cd /app && composer dump-autoload --optimize --no-dev")
    
    elif lang == "java":
        # Java: crée un pom.xml Maven avec les dépendances
        if deps_lang:
            commands.append("mkdir -p /app && cd /app")
            # Crée un pom.xml basique
            pom_content = """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.modal</groupId>
    <artifactId>app</artifactId>
    <version>1.0</version>
    <dependencies>"""
            
            for dep in deps_lang:
                name = dep.get("name", "").strip()
                version = dep.get("version", "LATEST")
                if name and ":" in name:  # format: groupId:artifactId
                    group, artifact = name.split(":", 1)
                    pom_content += f"""
        <dependency>
            <groupId>{group}</groupId>
            <artifactId>{artifact}</artifactId>
            <version>{version}</version>
        </dependency>"""
            
            pom_content += """
    </dependencies>
</project>"""
            commands.append(f'echo \'{pom_content}\' > /app/pom.xml')
            # Télécharge toutes les dépendances
            commands.append("cd /app && mvn dependency:resolve")
    
    return commands

# ============================================================================
# INTÉGRATION PYSHIM DANS L’EXÉCUTION PYTHON (function mode uniquement)
# ============================================================================

def _run_python_function_with_pyshim(
    *,
    workdir: str,
    module: Optional[str],
    func_name: str,
    args: List[Any],
    kwargs: Dict[str, Any],
    env_extra: Dict[str,str] | None = None,
) -> Dict[str, Any]:
    """
    Exécute un appel de fonction via le shim:
      python -c "<shim>" '<payload-json>'
    - Résout les marqueurs de fichiers en *chemins locaux* avant l’exécution.
    - Retourne stdout/stderr/returncode + function_return (si trouvé).
    """
    # Résolution des fichiers AVANT l’appel
    rargs, rkwargs = resolve_file_args(args, kwargs)
    payload = json.dumps({"args": rargs, "kwargs": rkwargs}, ensure_ascii=False)

    shim = build_pyshim()
    env = os.environ.copy()
    env.update(env_extra or {})
    if module:
        env["FUNCTORY_FUNC_MOD"] = module
    env["FUNCTORY_FUNC_NAME"] = func_name or "main"
    env.setdefault("SK_MATERIAL_ROOT", "/tmp/materialized")
    # (laisser SK_SHIM_RESOLVER/SK_SHIM_API_KEY/SK_MAX_DOWNLOAD_BYTES tels quels si fournis)

    os.makedirs(env["SK_MATERIAL_ROOT"], exist_ok=True)

    # Stream temps réel + on reconstitue stdout/stderr pour parse du retour
    env.setdefault("PYTHONUNBUFFERED", "1")
    proc = subprocess.Popen(
        [sys.executable, "-c", shim, payload],
        cwd=workdir or ".",
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        bufsize=1,
    )
    out_lines, err_lines = [], []
    def _pump(stream, sink, is_err=False):
        for line in iter(stream.readline, ""):
            sink.append(line)
            print(line, end="", flush=True) if not is_err else print(line, end="", flush=True, file=sys.stderr)
    t1 = Thread(target=_pump, args=(proc.stdout, out_lines, False), daemon=True)
    t2 = Thread(target=_pump, args=(proc.stderr, err_lines, True), daemon=True)
    t1.start(); t2.start()
    rc = proc.wait()
    t1.join(); t2.join()
    out, err = "".join(out_lines), "".join(err_lines)
    fun_ret = parse_sk_return(out)
    return {
        "stdout": out,
        "stderr": err,
        "returncode": rc,
        "function_return": fun_ret,
    }


def _build_apt_packages(deps_cli: list[dict]) -> list[str]:
    """Extrait la liste des packages apt à installer."""
    packages = []
    for dep in deps_cli:
        name = dep.get("name", "").strip()
        if name:
            packages.append(name)
    return packages


# ============================================================================
# CONSTRUCTION D'IMAGE MODAL AVEC PERSISTANCE TOTALE
# ============================================================================

def create_modal_image_with_persistence(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
) -> tuple[modal.Image, Dict, List[str]]:
    """
    Crée une image Modal avec TOUTES les dépendances persistées.
    Rien n'est installé au runtime = cold start ultra-rapide.
    
    Returns:
        Tuple (image, config, install_commands) 
    """
    lang = lang.strip().lower()
    deps_lang = _norm_dep_list(deps_lang or [])
    deps_cli = _norm_dep_list(deps_cli or [])
    
    # Récupère la configuration du langage
    if lang not in LANGUAGE_CONFIG:
        raise ValueError(f"Langage non supporté: {lang}. Langages supportés: {', '.join(LANGUAGE_CONFIG.keys())}")
    
    config = LANGUAGE_CONFIG[lang]
    
    # Construit l'image de base
    if "{version}" in config["image_base"]:
        image_name = config["image_base"].format(version=lang_version)
    else:
        image_name = config["image_base"]
    
    image = modal.Image.from_registry(image_name)
    
    # Liste des commandes d'installation pour le script
    install_commands = []
    
    # Installe les outils de build essentiels (non-interactif)
    base_packages = ["curl", "wget", "git", "build-essential", "ca-certificates"]
    image = image.apt_install(*base_packages)
    install_commands.append(
        'DEBIAN_FRONTEND=noninteractive apt-get update && '
        'apt-get install -y --no-install-recommends ' + " ".join(base_packages)
    )

    # Modal a besoin d'un interpréteur Python détectable dans l'image même si on exécute un autre langage.
    # On fait l'install en non-interactif et dans une seule couche avec update.
    if lang != "python":
        install_commands.append(
            'DEBIAN_FRONTEND=noninteractive apt-get update && '
            'apt-get install -y --no-install-recommends python3 python3-pip python3-venv python3-distutils'
        )
        install_commands.append('ln -sf $(command -v python3) /usr/local/bin/python || true')
        # Diagnostic explicite pour que Modal "voit" bien Python dans l'image
        install_commands.append('python3 -V || true')
        install_commands.append('python -V || true')
        install_commands.append('which python3 || true')
        install_commands.append('which python || true')
    
    # Setup spécifique au langage
    if config.get("setup_commands"):
        for cmd in config["setup_commands"]:
            image = image.run_commands(cmd)
            install_commands.append(cmd)
    
    # Configuration spéciale pour certains langages
    if lang == "python":
        # Upgrade pip et installe les outils de build Python
        image = image.pip_install("pip==24.2", "setuptools", "wheel", "cython")
        install_commands.append('pip install --upgrade pip==24.2 setuptools wheel cython')
    
    elif lang == "julia":
        # Installe PackageCompiler pour la précompilation
        # => quotes simples côté shell pour éviter l'enfer d'échappement
        image = image.run_commands(
            "julia -e 'using Pkg; Pkg.add(\"PackageCompiler\")'",
            "julia -e 'using Pkg; Pkg.update()'"
        )
        install_commands.extend([
            "julia -e 'using Pkg; Pkg.add(\"PackageCompiler\")'",
            "julia -e 'using Pkg; Pkg.update()'"
        ])
    
    elif lang == "node" or lang == "typescript":
        # Config npm minimale (éviter l'upgrade global de npm qui casse souvent les builds)
        image = image.run_commands("npm config set prefix /usr/local")
        install_commands.append("npm config set prefix /usr/local")
        
        if lang == "typescript":
            image = image.run_commands("npm install -g typescript @types/node")
            install_commands.append("npm install -g typescript @types/node")
    
    elif lang == "go":
        # Configure GOPATH et GO111MODULE
        image = image.run_commands(
            "go env -w GO111MODULE=on",
            "go env -w GOPATH=/go"
        )
        install_commands.extend([
            "go env -w GO111MODULE=on",
            "go env -w GOPATH=/go"
        ])
    
    elif lang == "rust":
        # Met à jour toolchain (ne plante pas si rustup absent)
        image = image.run_commands("rustup update || true")
        install_commands.append("rustup update || true")
    
    elif lang == "php":
        # Installe Composer
        image = image.run_commands(
            "curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer"
        )
        install_commands.append(
            "curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer"
        )
    
    elif lang == "java":
        # Installe Maven pour la gestion des dépendances
        image = image.apt_install("maven")
        install_commands.append("apt-get install -y maven")
    
    # Installe et persiste TOUTES les dépendances du langage
    deps_commands = build_persistent_deps_commands(lang, deps_lang, config)
    for cmd in deps_commands:
        image = image.run_commands(cmd)
        install_commands.append(cmd)
    
    # Installe les dépendances système CLI
    apt_packages = _build_apt_packages(deps_cli)
    if apt_packages:
        image = image.apt_install(*apt_packages)
        install_commands.append(f'apt-get install -y {" ".join(apt_packages)}')
    
    # Commandes de précompilation finale si nécessaire
    if lang == "julia" and config.get("precompile_commands"):
        for cmd in config["precompile_commands"]:
            image = image.run_commands(cmd)
            install_commands.append(cmd)
    
    # Optimisations finales
    if lang == "python":
        # Nettoie le cache pip mais garde les packages
        image = image.run_commands("pip cache purge || true")
        install_commands.append("pip cache purge || true")
    
    elif lang in ["node", "typescript"]:
        # Nettoie le cache npm mais garde node_modules
        image = image.run_commands("npm cache clean --force || true")
        install_commands.append("npm cache clean --force || true")
    
    # Nettoie les caches apt pour réduire la taille de l'image
    image = image.run_commands(
        "apt-get clean",
        "rm -rf /var/lib/apt/lists/*"
    )
    install_commands.extend([
        "apt-get clean",
        "rm -rf /var/lib/apt/lists/*"
    ])
    
    return image, config, install_commands


# ============================================================================
# GÉNÉRATION DU CODE D'EXÉCUTION OPTIMISÉ
# ============================================================================

def generate_optimized_execution_code(lang: str, config: Dict) -> str:
    """
    Génère le code d'exécution qui utilise les dépendances persistées.
    Aucune installation au runtime = démarrage instantané.
    """
    
    execution_mode = config.get("execution_mode", "native")
    file_ext = config.get("file_extension", ".txt")
    
    if lang == "python":
        # Python avec dépendances déjà installées
        return '''
def execute_code(code: str, extra_requirements: str = "") -> dict:
    """Exécute du code Python avec dépendances persistées."""
    import sys
    import tempfile
    import shutil
    import runpy
    from pathlib import Path
    
    # Note: Les dépendances principales sont DÉJÀ installées dans l'image
    # extra_requirements permet d'ajouter des packages supplémentaires temporaires
    
    tmp = tempfile.mkdtemp(prefix="modal-run-")
    try:
        script = Path(tmp) / "script.py"
        script.write_text(code, encoding="utf-8")
        
        # Installation de dépendances supplémentaires SI nécessaire (rare)
        if extra_requirements and extra_requirements.strip():
            import subprocess
            site = Path(tmp) / "site"
            site.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable, "-m", "pip", "install",
                "--no-input", "--disable-pip-version-check",
                "--target", str(site),
                *extra_requirements.split()
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if r.returncode != 0:
                return {"ok": False, "error": f"pip failed: {r.stderr or r.stdout}"}
            sys.path.insert(0, str(site))
        
        sys.path.insert(0, tmp)
        ns = runpy.run_path(str(script), run_name="__main__")
        return {"ok": True, "function_return": ns.get("result", ns)}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
'''
    
    elif lang in ["node", "typescript"]:
        # Node avec node_modules persisté
        runner = "node" if lang == "node" else "node"  # TS est transpilé en JS
        return f'''
def execute_code(code: str, extra_requirements: str = "") -> dict:
    """Exécute du code {lang} avec node_modules persisté."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Utilise le répertoire /app avec node_modules déjà installé
        os.chdir("/app")
        
        # Crée le fichier source
        ext = "{file_ext}"
        if "{lang}" == "typescript":
            ext = ".ts"
        
        with tempfile.NamedTemporaryFile(suffix=ext, mode="w", dir="/app", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Pour TypeScript, transpile d'abord
        if "{lang}" == "typescript":
            result = subprocess.run(
                ["tsc", source_file, "--outDir", "/tmp"],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode != 0:
                return {{"ok": False, "error": f"TypeScript compilation failed: {{result.stderr}}"}}
            
            # Exécute le JS généré
            js_file = source_file.replace(".ts", ".js").replace("/app", "/tmp")
            result = subprocess.run(
                ["{runner}", js_file],
                capture_output=True,
                text=True,
                timeout=60,
                env={{**os.environ, "NODE_PATH": "/app/node_modules"}}
            )
        else:
            # Exécute directement le JS avec node_modules
            result = subprocess.run(
                ["{runner}", source_file],
                capture_output=True,
                text=True,
                timeout=60,
                env={{**os.environ, "NODE_PATH": "/app/node_modules"}}
            )
        
        os.unlink(source_file)
        
        if result.returncode != 0:
            return {{"ok": False, "error": result.stderr or result.stdout}}
        
        return {{"ok": True, "function_return": {{"output": result.stdout, "stderr": result.stderr}}}}
    
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
'''
    
    elif lang == "julia":
        # Julia avec packages précompilés
        return '''
def execute_code(code: str, extra_requirements: str = "") -> dict:
    """Exécute du code Julia avec packages précompilés."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Crée le fichier source
        with tempfile.NamedTemporaryFile(suffix=".jl", mode="w", delete=False) as f:
            # Ajoute using pour les packages préinstallés (optionnel)
            f.write(code)
            source_file = f.name
        
        # Exécute Julia avec les packages précompilés
        # Le flag --compiled-modules=yes utilise les modules précompilés
        result = subprocess.run(
            ["julia", "--compiled-modules=yes", "--startup-file=no", source_file],
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, "JULIA_DEPOT_PATH": "/root/.julia"}
        )
        
        os.unlink(source_file)
        
        if result.returncode != 0:
            return {"ok": False, "error": result.stderr or result.stdout}
        
        return {"ok": True, "function_return": {"output": result.stdout, "stderr": result.stderr}}
    
    except Exception as e:
        return {"ok": False, "error": str(e)}
'''
    
    elif lang == "go":
        # Go avec modules en cache
        return '''
def execute_code(code: str, extra_requirements: str = "") -> dict:
    """Exécute du code Go avec modules en cache."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Utilise le répertoire /app avec go.mod
        os.chdir("/app")
        
        # Crée le fichier source
        with tempfile.NamedTemporaryFile(suffix=".go", mode="w", dir="/app", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Compile avec le cache de modules
        result = subprocess.run(
            ["go", "build", "-o", "/tmp/main", source_file],
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "GO111MODULE": "on", "GOPATH": "/go"}
        )
        
        if result.returncode != 0:
            return {"ok": False, "error": f"Go compilation failed: {result.stderr}"}
        
        # Exécute le binaire
        result = subprocess.run(
            ["/tmp/main"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        os.unlink(source_file)
        if os.path.exists("/tmp/main"):
            os.unlink("/tmp/main")
        
        if result.returncode != 0:
            return {"ok": False, "error": result.stderr or result.stdout}
        
        return {"ok": True, "function_return": {"output": result.stdout, "stderr": result.stderr}}
    
    except Exception as e:
        return {"ok": False, "error": str(e)}
'''
    
    elif lang == "rust":
        # Rust avec crates en cache
        return '''
def execute_code(code: str, extra_requirements: str = "") -> dict:
    """Exécute du code Rust avec crates en cache."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Utilise le répertoire /app avec Cargo.toml
        os.chdir("/app")
        
        # Crée le fichier source
        with tempfile.NamedTemporaryFile(suffix=".rs", mode="w", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Compile avec optimisation et cache de crates
        result = subprocess.run(
            ["rustc", "-O", "-L", "/app/target/release/deps", "-o", "/tmp/main", source_file],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            return {"ok": False, "error": f"Rust compilation failed: {result.stderr}"}
        
        # Exécute le binaire
        result = subprocess.run(
            ["/tmp/main"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        os.unlink(source_file)
        if os.path.exists("/tmp/main"):
            os.unlink("/tmp/main")
        
        if result.returncode != 0:
            return {"ok": False, "error": result.stderr or result.stdout}
        
        return {"ok": True, "function_return": {"output": result.stdout, "stderr": result.stderr}}
    
    except Exception as e:
        return {"ok": False, "error": str(e)}
'''
    
    elif execution_mode == "compiled":
        # Langages compilés génériques (C, C++, Swift)
        return f'''
def execute_code(code: str, extra_requirements: str = "") -> dict:
    """Exécute du code {lang} compilé."""
    import tempfile
    import subprocess
    import os
    
    try:
        with tempfile.NamedTemporaryFile(suffix="{file_ext}", mode="w", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        compile_cmd = "{config.get('compile_command', '')}".format(file=source_file)
        result = subprocess.run(
            compile_cmd.split(),
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            return {{"ok": False, "error": f"Compilation failed: {{result.stderr}}"}}
        
        result = subprocess.run(
            ["{config.get('runner_command', '/tmp/main')}"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        os.unlink(source_file)
        if os.path.exists("/tmp/main"):
            os.unlink("/tmp/main")
        
        if result.returncode != 0:
            return {{"ok": False, "error": result.stderr or result.stdout}}
        
        return {{"ok": True, "function_return": {{"output": result.stdout, "stderr": result.stderr}}}}
    
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
'''
    
    else:
        # Langages interprétés avec dépendances persistées (R, PHP)
        runner = config.get("runner_command", "echo")
        env_setup = ""
        
        if lang == "r":
            env_setup = 'env={**os.environ, "R_LIBS_USER": "/usr/local/lib/R/site-library"},'
        elif lang == "php":
            env_setup = 'cwd="/app",'
        
        return f'''
def execute_code(code: str, extra_requirements: str = "") -> dict:
    """Exécute du code {lang} avec dépendances persistées."""
    import tempfile
    import subprocess
    import os
    
    try:
        with tempfile.NamedTemporaryFile(suffix="{file_ext}", mode="w", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        result = subprocess.run(
            ["{runner}", source_file],
            capture_output=True,
            text=True,
            timeout=60,
            {env_setup}
        )
        
        os.unlink(source_file)
        
        if result.returncode != 0:
            return {{"ok": False, "error": result.stderr or result.stdout}}
        
        return {{"ok": True, "function_return": {{"output": result.stdout, "stderr": result.stderr}}}}
    
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
'''
    

def generate_bundle_execution_code(lang: str, config: Dict) -> str:
    """
    Génère le code d'exécution d'un BUNDLE (zip base64) pour le langage.
    Décompresse dans un répertoire temporaire, sélectionne un entrypoint par défaut,
    et exécute via runner / compilation selon le langage.
    """
    # Entrypoints par défaut par langage
    defaults = {
        "python": "main.py",
        "node": "index.js",
        "typescript": "index.ts",
        "julia": "main.jl",
        "go": "main.go",
        "rust": "main.rs",
        "r": "main.R",
        "php": "index.php",
        "c": "main.c",
        "cpp": "main.cpp",
        "swift": "main.swift",
        "kotlin": "Main.kt",
        "java": "Main.java",
    }
    default_ep = defaults.get(lang, "main.txt")
    runner = config.get("runner_command", "")
    exec_mode = config.get("execution_mode", "native")
    file_ext = config.get("file_extension", ".txt")

    # Python / Interprétés simples
    if lang in ["python", "r", "php", "julia", "node", "typescript"]:
        # Typescript: transpile si nécessaire
        ts_block = ""
        ts_exec  = ""
        if lang == "typescript":
            ts_block = '''
        # Transpile tout le projet TypeScript → /tmp/jsout
        js_out = os.path.join(tmp, "_jsout")
        os.makedirs(js_out, exist_ok=True)
        tsc = subprocess.run(
            ["tsc", "--outDir", js_out],
            cwd=tmp, capture_output=True, text=True, timeout=120
        )
        if tsc.returncode != 0:
            return {"ok": False, "error": f"TypeScript compilation failed: {tsc.stderr or tsc.stdout}"}
        # Map l'entrypoint .ts → .js si besoin
        if ep.endswith(".ts"):
            ep = os.path.join(js_out, os.path.relpath(ep, tmp)).replace(".ts", ".js")
        else:
            # si entrypoint non fourni, index.ts → index.js
            ep = os.path.join(js_out, "index.js") if not entrypoint else ep
'''
            ts_exec = ''
        return f'''
def execute_bundle(bundle_zip_b64: str, entrypoint: str | None = None, args: list[str] | None = None, env: dict | None = None) -> dict:
    import base64, zipfile, io, tempfile, os, subprocess, sys, shutil
    tmp = tempfile.mkdtemp(prefix="modal-bundle-")
    try:
        data = base64.b64decode(bundle_zip_b64)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.extractall(tmp)

        ep = entrypoint or "{default_ep}"
        ep = ep if os.path.isabs(ep) else os.path.join(tmp, ep)
        if not os.path.exists(ep):
            # fallback: chercher un premier fichier avec l'extension attendue
            cand = None
            for root, _, files in os.walk(tmp):
                for fn in files:
                    if fn.lower().endswith("{file_ext}"):
                        cand = os.path.join(root, fn); break
                if cand: break
            if not cand:
                return {{"ok": False, "error": f"Entrypoint '{{ep}}' introuvable (et aucun *{file_ext}* trouvé)."}}
            ep = cand
{ts_block}
        env2 = os.environ.copy()
        if env:
            env2.update({{k:str(v) for k,v in env.items()}})

        if "{lang}" == "python":
            cmd = [sys.executable, ep] + (args or [])
        elif "{lang}" == "julia":
            cmd = ["julia", "--compiled-modules=yes", "--startup-file=no", ep] + (args or [])
            env2["JULIA_DEPOT_PATH"] = "/root/.julia"
        else:
            # node / ts / r / php
            runner = "{runner}" or ("node" if "{lang}" in ["node","typescript"] else "{runner}")
            cmd = [runner, ep] + (args or [])

        r = subprocess.run(cmd, cwd=os.path.dirname(ep), env=env2, capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            return {{"ok": False, "error": r.stderr or r.stdout}}
        return {{"ok": True, "function_return": {{"output": r.stdout, "stderr": r.stderr}}}}
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
'''

    # Go / Rust / compilés génériques
    if lang == "go":
        return '''
def execute_bundle(bundle_zip_b64: str, entrypoint: str | None = None, args: list[str] | None = None, env: dict | None = None) -> dict:
    import base64, zipfile, io, tempfile, os, subprocess, shutil
    tmp = tempfile.mkdtemp(prefix="modal-bundle-go-")
    try:
        data = base64.b64decode(bundle_zip_b64)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.extractall(tmp)
        ep = entrypoint or "main.go"
        ep = ep if os.path.isabs(ep) else os.path.join(tmp, ep)
        env2 = os.environ.copy()
        if env: env2.update({k:str(v) for k,v in env.items()})

        if os.path.exists(os.path.join(tmp, "go.mod")):
            build = subprocess.run(["go","build","-o","/tmp/main","."], cwd=tmp, env=env2, capture_output=True, text=True, timeout=300)
        else:
            build = subprocess.run(["go","build","-o","/tmp/main", ep], cwd=tmp, env=env2, capture_output=True, text=True, timeout=300)
        if build.returncode != 0:
            return {"ok": False, "error": build.stderr or build.stdout}
        run = subprocess.run(["/tmp/main", *(args or [])], env=env2, capture_output=True, text=True, timeout=900)
        if run.returncode != 0:
            return {"ok": False, "error": run.stderr or run.stdout}
        return {"ok": True, "function_return": {"output": run.stdout, "stderr": run.stderr}}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
'''
    if lang == "rust":
        return '''
def execute_bundle(bundle_zip_b64: str, entrypoint: str | None = None, args: list[str] | None = None, env: dict | None = None) -> dict:
    import base64, zipfile, io, tempfile, os, subprocess, shutil
    tmp = tempfile.mkdtemp(prefix="modal-bundle-rs-")
    try:
        data = base64.b64decode(bundle_zip_b64)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.extractall(tmp)
        if os.path.exists(os.path.join(tmp, "Cargo.toml")):
            return {"ok": False, "error": "Les projets Cargo complets ne sont pas supportés dans ce runner (utilise un fichier unique main.rs)."}
        ep = entrypoint or "main.rs"
        ep = ep if os.path.isabs(ep) else os.path.join(tmp, ep)
        build = subprocess.run(["rustc","-O","-o","/tmp/main", ep], cwd=tmp, capture_output=True, text=True, timeout=300)
        if build.returncode != 0:
            return {"ok": False, "error": build.stderr or build.stdout}
        run = subprocess.run(["/tmp/main", *(args or [])], capture_output=True, text=True, timeout=900)
        if run.returncode != 0:
            return {"ok": False, "error": run.stderr or run.stdout}
        return {"ok": True, "function_return": {"output": run.stdout, "stderr": run.stderr}}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
'''
    # Compilés génériques (C/C++/Swift/Java/Kotlin via compile_command/runner_command)
    compile_cmd = config.get("compile_command", "").replace("{file}", "{file}")
    runner_cmd  = config.get("runner_command", "/tmp/main")
    return f'''
def execute_bundle(bundle_zip_b64: str, entrypoint: str | None = None, args: list[str] | None = None, env: dict | None = None) -> dict:
    import base64, zipfile, io, tempfile, os, subprocess, shutil
    tmp = tempfile.mkdtemp(prefix="modal-bundle-{lang}-")
    try:
        data = base64.b64decode(bundle_zip_b64)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.extractall(tmp)
        ep = entrypoint or "{default_ep}"
        ep = ep if os.path.isabs(ep) else os.path.join(tmp, ep)
        env2 = os.environ.copy()
        if env: env2.update({{k:str(v) for k,v in env.items()}})
        # compile
        cmd = "{compile}".format(file=ep)
        build = subprocess.run(cmd.split(), cwd=tmp, env=env2, capture_output=True, text=True, timeout=600)
        if build.returncode != 0:
            return {{"ok": False, "error": build.stderr or build.stdout}}
        # run
        run = subprocess.run("{runner}".split() + (args or []), cwd=tmp, env=env2, capture_output=True, text=True, timeout=900)
        if run.returncode != 0:
            return {{"ok": False, "error": run.stderr or run.stdout}}
        return {{"ok": True, "function_return": {{"output": run.stdout, "stderr": run.stderr}}}}
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
'''.replace("{compile}", compile_cmd).replace("{runner}", runner_cmd)


# ============================================================================
# CRÉATION ET DÉPLOIEMENT AVEC PERSISTANCE TOTALE
# ============================================================================

def build_and_deploy_runtime(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
    modal_env: str = "main",
    app_name: str | None = None,
) -> dict:
    """
    Construit et déploie un environnement runtime avec persistance totale.
    TOUTES les dépendances sont dans l'image = cold start ultra-rapide.
    """
    try:
        deps_lang = _norm_dep_list(deps_lang or [])
        deps_cli = _norm_dep_list(deps_cli or [])
        
        # Vérifie que le langage est supporté
        lang_lower = lang.strip().lower()
        if lang_lower not in LANGUAGE_CONFIG:
            supported = ", ".join(sorted(LANGUAGE_CONFIG.keys()))
            return {
                "ok": False,
                "error": f"Langage '{lang}' non supporté. Langages disponibles: {supported}"
            }
        
        # Calcule le hash unique basé sur TOUT
        build_hash = compute_runtime_env_hash(
            lang=lang_lower,
            lang_version=lang_version,
            deps_lang=deps_lang,
            deps_cli=deps_cli,
        )
        
        # Génère les noms
        if not app_name:
            safe_version = lang_version.replace('.', '').replace('-', '')
            app_name = f"functory-{lang_lower}-{safe_version}-{build_hash[:8]}"
        
        image_name = f"img_{build_hash[:12]}"
        func_name = "run_script"
        
        print(f"🔧 Configuration du runtime:")
        print(f"  📦 Langage: {lang_lower} v{lang_version}")
        print(f"  🎯 Niveau: {LANGUAGE_CONFIG[lang_lower]['level']}")
        print(f"  ⚡ Mode: {LANGUAGE_CONFIG[lang_lower].get('execution_mode', 'native')}")
        print(f"  💾 Persistance: Activée (toutes les dépendances dans l'image)")
        print(f"  🏷️  App: {app_name}")
        print(f"  🔑 Hash: {build_hash[:16]}...")
        
        if deps_lang:
            print(f"  📚 Dépendances {lang_lower}: {len(deps_lang)} packages")
            for dep in deps_lang[:3]:  # Affiche les 3 premières
                name = dep.get("name")
                version = dep.get("version", "latest")
                print(f"     - {name} @ {version}")
            if len(deps_lang) > 3:
                print(f"     ... et {len(deps_lang) - 3} autres")
        
        if deps_cli:
            print(f"  🛠️  Dépendances système: {', '.join([d['name'] for d in deps_cli])}")
        
        # Crée l'image avec persistance totale
        print("\n📦 Construction de l'image avec persistance...")
        image, config, install_commands = create_modal_image_with_persistence(
            lang=lang_lower,
            lang_version=lang_version,
            deps_lang=deps_lang,
            deps_cli=deps_cli,
        )
        
        # Génère le code d'exécution optimisé
        execution_code = generate_optimized_execution_code(lang_lower, config)
        
        # Crée le script Modal avec toutes les commandes
        modal_script = f"""#!/usr/bin/env python3
# Script Modal généré automatiquement avec persistance totale
# App: {app_name}
# Langage: {lang_lower} v{lang_version}
# Hash: {build_hash}
# Dépendances: TOUTES persistées dans l'image

import os
os.environ["MODAL_ENVIRONMENT"] = "{modal_env}"

import modal
modal.enable_output()

# Créer l'app
app = modal.App("{app_name}")

# Construire l'image avec TOUTES les dépendances persistées
print("🔨 Construction de l'image avec dépendances persistées...")
"""
        
        # Ajoute les commandes de construction d'image
        for i, cmd in enumerate(install_commands):
            # Insère la commande comme littéral Python sûr
            # (json.dumps gère tous les échappements proprement)
            cmd_literal = json.dumps(cmd)
            if i == 0:
                modal_script += f'\nimage = modal.Image.from_registry("{config["image_base"].format(version=lang_version) if "{version}" in config["image_base"] else config["image_base"]}")'
            modal_script += f"\nimage = image.run_commands({cmd_literal})"

        # On imprime le nombre réel de dépendances (valeur figée) – pas de set {3}, juste 3 😄
        modal_script += f"\nprint('✅ Image construite avec {len(deps_lang)} dépendances {lang_lower} persistées')\n"

        # Fonction d'exécution optimisée (fichier unique) + exécution bundle
        modal_script += f"\n{execution_code}\n"
        bundle_code = generate_bundle_execution_code(lang_lower, config)
        modal_script += f"\n{bundle_code}\n"

        modal_script += """\n@app.function(
    image=image, 
    timeout=60*15,
    memory=1024,  # 1GB de RAM pour les gros calculs
    cpu=1.0  # 1 CPU complet
)
def run_script(code: str, extra_requirements: str = "") -> dict:
    \"\"\"
    Exécute du code {lang_lower} avec dépendances persistées.
    Cold start ultra-rapide car tout est déjà dans l'image.
    \"\"\"
    return execute_code(code, extra_requirements)

@app.function(
    image=image,
    timeout=60*30,
    memory=2048,
    cpu=1.0
)
def run_bundle(bundle_zip_b64: str, entrypoint: str | None = None, args: list[str] | None = None, env: dict | None = None) -> dict:
    \"\"\"
    Exécute un BUNDLE (zip base64) pour ce langage.
    \"\"\"
    return execute_bundle(bundle_zip_b64, entrypoint, args, env)


if __name__ == "__main__":
    print("🚀 Déploiement de l'app sur Modal...")
    app.deploy()
    print("✅ App déployée avec succès!")
    print("⚡ Cold start optimisé: toutes les dépendances sont persistées")
"""
        
        # Écrire et déployer
        import tempfile
        script_file = tempfile.NamedTemporaryFile(
            mode='w', 
            suffix='.py', 
            prefix=f'modal_{app_name}_',
            delete=False
        )
        script_path = script_file.name
        script_file.write(modal_script)
        script_file.close()
        
        print(f"📝 Script Modal généré: {script_path}")
        print("🚀 Déploiement sur Modal (cela peut prendre quelques minutes la première fois)...")
        
        import subprocess
        # Stream des logs du script de déploiement (modal.enable_output() dedans renverra la sauce)
        rc = _stream_cmd(
            [sys.executable, script_path],
            env={**os.environ, "MODAL_ENVIRONMENT": modal_env},
        )
        
        # Nettoyer
        try:
            os.unlink(script_path)
        except:
            pass
        
        if rc != 0:
            # On n'a plus capture_output=True, stdout/stderr peuvent être None.
            # Les logs ont déjà été streamés par modal.enable_output().
            raise Exception("Déploiement échoué (voir les logs ci-dessus)")
        
        print("✅ App déployée sur Modal avec persistance totale!")
        print("⚡ Prochaines exécutions: cold start < 2s grâce aux dépendances persistées")
        
        return {
            "ok": True,
            "build_hash": build_hash,
            "app_name": app_name,
            "image_name": image_name,
            "func_name": func_name,
            "func_name_bundle": "run_bundle",
            "modal_env": modal_env,
            "lang": lang_lower,
            "lang_version": lang_version,
            "level": LANGUAGE_CONFIG[lang_lower]["level"],
            "execution_mode": LANGUAGE_CONFIG[lang_lower].get("execution_mode", "native"),
            "deps_persisted": len(deps_lang),
            "message": f"Runtime {lang_lower} v{lang_version} avec {len(deps_lang)} dépendances persistées"
        }
    
    except Exception as e:
        import traceback
        return {
            "ok": False,
            "error": str(e),
            "traceback": traceback.format_exc(),
        }


def run_in_runtime(
    *,
    app_name: str,
    func_name: str,
    code: str,
    requirements: list[str] | None = None,
    app_object: Any = None,
    bundle_dir: Optional[str] = None,
    bundle_zip_b64: Optional[str] = None,
    entrypoint: Optional[str] = None,
    args: Optional[List[str]] = None,
    env_vars: Optional[Dict[str, str]] = None,
    function: Optional[str] = None,         # "pkg.mod:main" ou "main"
    func_args: Optional[List[Any]] = None,
    func_kwargs: Optional[Dict[str, Any]] = None,
    **kwargs
) -> dict:
    """
    Exécute du code dans un runtime avec dépendances persistées.
    Les dépendances principales sont déjà dans l'image = démarrage instantané.
    """
    try:
        # --- PYSHIM BRANCH (function) --------------------------------------
        # Si `function` est fourni, exécution directe d'une fonction Python
        # dans le répertoire de travail (bundle_dir si fourni, sinon cwd).
        # Exemples :
        #   function="pkg.module:main"
        #   function="main" avec entrypoint="app.py"
        if function:
            # Déduction module/fonction
            if ":" in function:
                py_mod, py_func = function.split(":", 1)
            else:
                if entrypoint:
                    # entrypoint => fichier/module à charger, function => nom de la fonction
                    py_mod, py_func = entrypoint, function
                else:
                    # Sans entrypoint, on accepte un chemin .py explicite
                    if function.endswith(".py") or ("/" in function) or ("\\" in function):
                        py_mod, py_func = function, "main"
                    else:
                        return {
                            "ok": False,
                            "error": ("function ambigu: fournissez 'pkg.mod:fn', "
                                      "ou bien donnez 'entrypoint' (fichier .py) + function.")
                        }

            workdir = bundle_dir or os.getcwd()

            call_env = {
                # Propage les variables utiles au resolver dans le container Modal
                "SK_SHIM_RESOLVER": os.getenv("SK_SHIM_RESOLVER",""),
                "SK_SHIM_API_KEY": os.getenv("SK_SHIM_API_KEY",""),
                "SK_MAX_DOWNLOAD_BYTES": os.getenv("SK_MAX_DOWNLOAD_BYTES",""),
                "SK_MATERIAL_ROOT": os.getenv("SK_MATERIAL_ROOT","/tmp/materialized"),
                "SK_RETURN_MAX_MB": os.getenv("SK_RETURN_MAX_MB","32000"),
            }

            # + variables d'environnement explicites passées par l'appelant
            if env_vars:
                call_env.update({str(k): str(v) for k, v in (env_vars or {}).items()})

            res = _run_python_function_with_pyshim(
                workdir=workdir,                    # là où tu poses le bundle / cwd
                module=py_mod,
                func_name=py_func or "main",
                args=func_args or [],
                kwargs=func_kwargs or {},
                env_extra=call_env,
            )

            return {
                "ok": res["returncode"] == 0,
                "stdout": res["stdout"],
                "stderr": res["stderr"],
                "function_return": res["function_return"],
                "meta": {
                    "returncode": res["returncode"],
                }
            }
        # Si bundle demandé, on route vers run_bundle
        if bundle_dir or bundle_zip_b64:
            # Prépare le ZIP b64 si un dossier est fourni
            b64 = bundle_zip_b64
            if bundle_dir:
                ignore_names = {".git", "__pycache__", "node_modules", ".venv", ".mypy_cache", ".pytest_cache"}
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                    for root, dirs, files in os.walk(bundle_dir):
                        # filtre dossiers ignorés
                        dirs[:] = [d for d in dirs if d not in ignore_names]
                        for f in files:
                            if f.startswith(".DS_Store"):
                                continue
                            full = os.path.join(root, f)
                            rel  = os.path.relpath(full, bundle_dir)
                            zf.write(full, rel)
                b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

            fn = modal.Function.from_name(app_name, "run_bundle")
            call = fn.spawn(b64, entrypoint, args or [], env_vars or {})
            log_proc = None
            try:
                log_proc = _start_modal_app_logs(app_name, env={**os.environ, "MODAL_ENVIRONMENT": os.environ.get("MODAL_ENVIRONMENT", "main")})
            except Exception:
                pass
            try:
                result = call.get()
            finally:
                if log_proc and log_proc.poll() is None:
                    try:
                        log_proc.terminate()
                    except Exception:
                        pass
            return result

        # Chemin classique "un seul fichier" — on spawn + on stream les logs de l'app en parallèle
        reqs_line = " ".join(requirements or [])
        fn = modal.Function.from_name(app_name, func_name)
        call = fn.spawn(code, reqs_line)
        log_proc = None
        try:
            log_proc = _start_modal_app_logs(app_name, env={**os.environ, "MODAL_ENVIRONMENT": os.environ.get("MODAL_ENVIRONMENT", "main")})
        except Exception:
            pass  # pas bloquant si le binaire 'modal' n'est pas présent
        try:
            result = call.get()  # bloque jusqu'au résultat
        finally:
            if log_proc and log_proc.poll() is None:
                try:
                    log_proc.terminate()
                except Exception:
                    pass
        return result
        
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ============================================================================
# INFORMATIONS ET STATISTIQUES
# ============================================================================

def list_supported_languages() -> Dict[str, List[str]]:
    """Retourne la liste des langages supportés par niveau."""
    level1 = []
    level2 = []
    
    for lang, config in LANGUAGE_CONFIG.items():
        info = f"{lang} ({'compilé' if config.get('execution_mode') == 'compiled' else 'interprété'})"
        if config["level"] == 1:
            level1.append(info)
        else:
            level2.append(info)
    
    return {
        "level1": sorted(level1),
        "level2": sorted(level2),
    }


def estimate_cold_start_time(lang: str, deps_count: int = 0) -> str:
    """
    Estime le temps de cold start avec dépendances persistées.
    """
    lang = lang.strip().lower()
    if lang not in LANGUAGE_CONFIG:
        return "Langage non supporté"
    
    config = LANGUAGE_CONFIG[lang]
    mode = config.get("execution_mode", "native")
    
    # Avec persistance, les temps sont drastiquement réduits
    if mode == "compiled":
        base_time = 0.5  # Binaire compilé = très rapide
    elif mode == "precompiled":
        base_time = 0.8  # Julia précompilée
    elif mode in ["native", "jvm", "transpiled"]:
        base_time = 1.0  # Interprété mais deps persistées
    else:
        base_time = 1.5
    
    # Ajoute un petit overhead selon le nombre de deps (déjà installées)
    overhead = min(deps_count * 0.01, 0.5)  # Max 0.5s d'overhead
    
    total = base_time + overhead
    return f"~{total:.1f}s (avec {deps_count} deps persistées)"


# ============================================================================
# TEST RAPIDE
# ============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("🚀 MODAL RUNTIME v4 - PERSISTANCE TOTALE DES DÉPENDANCES")
    print("=" * 80)
    
    langs = list_supported_languages()
    print("\n📚 Langages supportés avec persistance:")
    print(f"  ⚡ Niveau 1: {', '.join(langs['level1'])}")
    print(f"  📦 Niveau 2: {', '.join(langs['level2'])}")
    
    print("\n💾 Principe de persistance:")
    print("  - TOUTES les dépendances sont installées dans l'image Docker")
    print("  - Rien n'est installé au runtime = démarrage instantané")
    print("  - Le hash change si les dépendances changent = nouvelle image")
    
    # Test avec Python et numpy
    print("\n" + "=" * 80)
    print("TEST: Python 3.12.3 avec numpy persisté")
    print("=" * 80)
    
    result = build_and_deploy_runtime(
        lang="python",
        lang_version="3.12.3",
        deps_lang=[
            {"name": "numpy", "version": "1.26.4"},
            {"name": "pandas", "version": "2.1.4"},
            {"name": "scipy", "version": "1.11.4"}
        ],
        deps_cli=[{"name": "ffmpeg"}],
        modal_env="main",
    )
    
    if result.get("ok"):
        print(f"\n✅ Succès!")
        print(f"  App: {result['app_name']}")
        print(f"  Dépendances persistées: {result['deps_persisted']}")
        print(f"  Cold start estimé: {estimate_cold_start_time('python', 3)}")
        
        test_code = """
import sys
import platform
import numpy as np
import pandas as pd
import scipy

# Test que les libs sont disponibles instantanément
arr = np.array([1, 2, 3, 4, 5])
df = pd.DataFrame({"col": arr})

result = {
    "python": platform.python_version(),
    "numpy": np.__version__,
    "pandas": pd.__version__,
    "scipy": scipy.__version__,
    "sum": int(arr.sum()),
    "message": "Dépendances chargées instantanément!"
}
"""
        
        import time
        start = time.time()
        exec_result = run_in_runtime(
            app_name=result["app_name"],
            func_name="run_script",
            code=test_code,
        )
        elapsed = time.time() - start
        
        print(f"\n📊 Résultat de l'exécution:")
        if exec_result.get("ok"):
            data = exec_result.get("function_return", {})
            print(f"  ⏱️  Temps total: {elapsed:.2f}s")
            print(f"  🐍 Python: {data.get('python')}")
            print(f"  📦 Numpy: {data.get('numpy')}")
            print(f"  📊 Pandas: {data.get('pandas')}")
            print(f"  🔬 Scipy: {data.get('scipy')}")
            print(f"  ✅ {data.get('message')}")
        else:
            print(f"  ❌ Erreur: {exec_result.get('error')}")
    else:
        print(f"❌ Erreur: {result.get('error')}")
    
    print("\n" + "=" * 80)
    print("✨ Avec la persistance, les cold starts sont ultra-rapides!")
    print("=" * 80)