#cluster/client_ray/client/functory_ray_client.py

import os, time, shlex, subprocess, ray, re, json, tempfile, pathlib, shutil, io, zipfile
from datetime import datetime
import threading

# ========= CONFIG (défauts conservés) =========
RAY_ADDR = "ray://localhost:31001"

PYVER = "3.12.3"
REQS  = "numpy==2.1.1 pandas==2.2."

MICROMAMBA_BIN = "/usr/local/bin/micromamba"

# NAS (goldens)
GOLDEN_ROOT = "/opt/conda/conda/golden-envs-zipped".replace("/conda/conda/","/conda/") if True else "/opt/conda/golden-envs-zipped"
GOLDEN_ROOT = "/opt/conda/golden-envs-zipped"  # (répété pour respecter l'original exact)

# Locaux (rapides)
ENV_ROOT = "/tmp/functory-envs"    # préfixes micromamba/overlay/mount
TMP_ROOT = "/tmp/functory-tmp"     # temp extract, mounts

CLEANUP = True

# 'scoped' : ne supprime que ce qui appartient au run courant (par défaut, safe)
# 'aggressive' : ajoute des globs /tmp/... (proche du script cluster_clean_workers.py)
# 'off' : désactive le post-clean extra (tu gardes le comportement actuel)
POSTRUN_CLEAN_MODE = os.environ.get("SK_POSTRUN_CLEAN_MODE", "scoped").strip().lower()
KEEP_FILECACHE     = str(os.environ.get("SK_KEEP_FILECACHE", "1")).lower() in ("1","true","yes","y")
POSTRUN_MAX_GLOB_AGE_S = int(os.environ.get("SK_POSTRUN_MAX_GLOB_AGE_S", "1800"))  # 30 min

# === Publishing strategy switches ===
# Option A: packer depuis un prefix propre *avant run* (reproduce explicite)
PACK_BEFORE_RUN = False
# Option B: si env changé après run, reproduce depuis explicit_after et packer ce prefix propre
REPRODUCE_FOR_PUBLISH_AFTER_RUN = True
SQUASHFS_JOBS = (os.cpu_count() or 4)

# Archives
ARCH_EXT = ".tar.lz4"
LZ4_COMPRESS = "lz4 -z -q -1"
LZ4_DECOMPRESS = "lz4 -d -q"

# === Publication (fin de run) ===
PUBLISH_AFTER_RUN = True
# "none" | "explicit" | "explicit+lz4" | "explicit+sqsh" | "all"
PUBLISH_MODE = "explicit+sqsh"

# SquashFS fast-path
SQUASHFS_EXT = ".sqsh"
SQUASHFS_COMP = "lz4"  # comp rapide pour mounts rapides

# ====== Résolution de fichiers externes (NEW) ======
# Chemins autorisés en lecture directe (NAS local sur les workers)
ALLOWED_PATH_PREFIXES = ["/mnt/nas", "/data"]
# Remapping automatique de préfixes (client -> worker)
PATH_REMAPPINGS = [
    ("/Volumes/data", "/mnt/nas"),   # macOS -> Linux (exemple)
]
# Dossier de cache local (pour téléchargements S3)
FILECACHE_ROOT = os.path.join(TMP_ROOT, "filecache")
# Taille max (octets) pour sécurité réseau (None = illimité)
MAX_DOWNLOAD_BYTES = None  # ex: 200 * 1024**3 pour 200GB
# ===================================================

# ====== Résolveur embarqué ======
EMBED_RESOLVER = True  # démarre un /resolve intégré si SK_SHIM_RESOLVER n'est pas déjà défini
RESOLVER_BIND = os.environ.get("SK_RESOLVER_BIND", "0.0.0.0")    # interface d’écoute locale
RESOLVER_PORT = int(os.environ.get("SK_RESOLVER_PORT", "8811"))  # port d’écoute
RESOLVER_PUBLIC_HOST = os.environ.get("SK_RESOLVER_PUBLIC_HOST", "")  # IP/hostname joignable par les workers
RESOLVER_API_KEY = os.environ.get("SK_SHIM_API_KEY", "")  # réutilise la même clé que côté workers
RESOLVER_TTL = int(os.environ.get("SK_PRESIGN_TTL", "900"))  # secondes

# S3/MinIO (utilisés seulement côté client/driver pour présigner)
# Hérite de l'env si présent (AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_ENDPOINT_URL_S3 / AWS_REGION / AWS_S3_FORCE_PATH_STYLE)
DEFAULT_BUCKET_ENV = os.environ.get("DEFAULT_BUCKET", "").strip()
MAPPINGS_JSON_ENV  = os.environ.get("MAPPINGS_JSON", "{}").strip()


# ---------- helpers génériques (inchangés) ----------
def _run(cmd):
    if isinstance(cmd, str):
        cmd = shlex.split(cmd)
    return subprocess.run(cmd, capture_output=True, text=True)

def _which(name: str) -> bool:
    return _run(f"bash -lc 'command -v {shlex.quote(name)} >/dev/null 2>&1'").returncode == 0

def _parse_reqs(reqs_str: str):
    if not reqs_str or not reqs_str.strip():
        return [], {}
    toks = shlex.split(reqs_str)
    dep_names, exact_versions = [], {}
    for t in toks:
        name = re.split(r"[=<>!~\[]", t, 1)[0].strip().lower()
        if not name: continue
        dep_names.append(name)
        m_eq = re.search(r"(?:==|=)\s*([0-9][^,\s]*)", t)
        if m_eq:
            exact_versions[name] = m_eq.group(1)
    return sorted(set(dep_names)), exact_versions

def _golden_exact_name_from_versions(pyver: str, versions: dict):
    if not versions:
        return f"py-{pyver}"
    items = sorted(versions.items(), key=lambda kv: kv[0])
    inner = ",".join(f"{k} {v}" for k, v in items)
    return f"py-{pyver}[{inner}]"

def _sidecar_explicit(root: str, env_name: str): return os.path.join(root, f"{env_name}.explicit.txt")
def _sidecar_pip(root: str, env_name: str):      return os.path.join(root, f"{env_name}.pip-requirements.txt")
def _sidecar_meta(root: str, env_name: str):     return os.path.join(root, f"{env_name}.golden_meta.json")
def _arch_path(root: str, env_name: str):        return os.path.join(root, f"{env_name}{ARCH_EXT}")
def _sqsh_path(root: str, env_name: str):        return os.path.join(root, f"{env_name}{SQUASHFS_EXT}")

def _sanitize_explicit(text: str) -> str:
    out, saw = [], False
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"): continue
        if line.startswith("prefix:"): continue
        if line == "@EXPLICIT":
            saw = True; out.append(line); continue
        if line.startswith(("http://","https://","ftp://","file://")):
            out.append(line)
    if not saw:
        out.insert(0, "@EXPLICIT")
    return "\n".join(out) + "\n"

def _atomic_write_text(path: str, content: str):
    pathlib.Path(os.path.dirname(path)).mkdir(parents=True, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f: f.write(content)
    os.replace(tmp, path)

def _atomic_write_json(path: str, obj: dict):
    pathlib.Path(os.path.dirname(path)).mkdir(parents=True, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f: json.dump(obj, f, indent=2, sort_keys=True)
    os.replace(tmp, path)

def _zip_dir_to_bytes(src_path: str) -> bytes:
    """Crée un zip en mémoire à partir d'un dossier / d'un .py / d'un .zip existant."""
    p = pathlib.Path(src_path)
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        if p.is_dir():
            base = p.resolve()
            for fs_obj in base.rglob("*"):
                if fs_obj.is_file():
                    arcname = str(fs_obj.relative_to(base)).replace("\\", "/")
                    zf.write(fs_obj, arcname)
        elif p.is_file():
            if p.suffix.lower() == ".zip":
                with zipfile.ZipFile(p, "r",) as rz:
                    for info in rz.infolist():
                        zf.writestr(info, rz.read(info.filename))
            else:
                zf.write(p, p.name)  # zip avec ce fichier à la racine
        else:
            raise FileNotFoundError(f"bundle path not found: {src_path}")
    return bio.getvalue()


# ---------- tâche ray (streaming + bundles + appel de fonction) ----------
@ray.remote
def _run_in_mamba(pyver=PYVER,
                  reqs=REQS,
                  micromamba_bin=MICROMAMBA_BIN,
                  golden_root=GOLDEN_ROOT,
                  env_root=ENV_ROOT,
                  tmp_root=TMP_ROOT,
                  cleanup=CLEANUP,
                  code=None,
                  publish_after_run=PUBLISH_AFTER_RUN,
                  publish_mode=PUBLISH_MODE,
                  progress_queue=None,
                  # bundle
                  bundle_bytes: bytes | None = None,
                  bundle_type: str | None = None,   # "zip"
                  entrypoint: str | None = None,
                  run_args: list | None = None,
                  # --- appel de fonction dans bundle ---
                  call_mode: str | None = None,     # None | "func"
                  func_module: str | None = None,   # ex: "mypkg.mymod" (par défaut déduit de entrypoint)
                  func_name: str | None = None,     # ex: "main"
                  func_args_json: str | None = None # JSON: {"args":[...], "kwargs":{...}}
                  ):
    import os, time, shlex, subprocess, pathlib, tempfile, shutil, re, json, importlib, importlib.metadata, sys, io, zipfile, runpy, hashlib

    # --- caps/redaction configurables par env ---
    try:
        LOGS_MAX_CHARS   = int(os.environ.get("SK_LOGS_MAX_CHARS", "200000"))
    except Exception:
        LOGS_MAX_CHARS = 200000
    try:
        RESULT_MAX_CHARS = int(os.environ.get("SK_RESULT_MAX_CHARS", "200000"))
    except Exception:
        RESULT_MAX_CHARS = 200000

    def _redact_sk_ret(s: str) -> str:
        """Remplace content_b64 par un placeholder compact dans la ligne JSON de retour."""
        try:
            import re as _re, math as _math
            def _repl(m):
                b64 = m.group(1)
                approx = int(len(b64) * 3 / 4)
                return f'"content_b64":"<omitted ~{approx} bytes>"'
            return _re.sub(r'"content_b64"\s*:\s*"([^"]+)"', _repl, s)
        except Exception:
            return s

    def _clip(s: str, max_chars: int, label: str) -> str:
        if not isinstance(s, str):
            return s
        n = len(s)
        if n <= max_chars:
            return s
        return f"[TRUNCATED {label}: kept last {max_chars} of {n} chars]\n" + s[-max_chars:]

    # --- suppression ciblée de lignes de log/stream ---
    SUPPRESS_PATTERNS = [
        r"^WARNING: The directory '.*/\.cache/pip'.*",   # pip cache permission
        r"^The cache has been disabled\.",               # pip cache disabled suite
        r"^umount: .* not mounted\.$",                   # umount bruit
        r"^fusermount: .*not mounted.*$",                # fusermount bruit
    ]
    def _suppress(line: str) -> bool:
        try:
            return any(re.search(p, line) for p in SUPPRESS_PATTERNS)
        except Exception:
            return False

    # --- helpers streaming ---
    def _emit(stage: str, msg: str = None, kind: str = "event", data: dict = None):
        if progress_queue is None:
            return
        evt = {"t": time.time(), "stage": stage, "kind": kind}
        if msg is not None: evt["msg"] = msg
        if data: evt.update(data)
        try:
            progress_queue.put(evt, timeout=0.01)
        except Exception:
            pass

    def run(cmd, popen=False, stream_tag: str = None, env=None, cwd=None, log: bool = True):
        if isinstance(cmd, str): cmd = shlex.split(cmd)
        if not popen:
            r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd)
            try:
                if r.stderr:
                    if log and r.stderr:
                        _err = r.stderr if r.stderr.endswith("\n") else r.stderr + "\n"
                        for _line in _err.splitlines(True):
                            if not _suppress(_line):
                                logs.append(_line)
            except NameError:
                pass
            return r

        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, bufsize=1, universal_newlines=True, env=env, cwd=cwd)
        out_lines = []
        for line in iter(p.stdout.readline, ''):
            # --- NE PAS EMETTRE la ligne JSON de retour dans les logs/SSE, mais la garder en stdout ---
            _is_func_ret = False
            try:
                _ls = line.lstrip()
                _is_func_ret = _ls.startswith('{"_sk_func_return"') or _ls.startswith("{'_sk_func_return'")
            except Exception:
                pass

            if _suppress(line):  # suppression existante (warnings pip, umount, etc.)
                continue

            out_lines.append(line)

            if log and (not _is_func_ret):
                logs.append(line)
                if stream_tag:
                    _emit(stream_tag, line, kind="log")
        p.stdout.close()
        rc = p.wait()
        class R:
            returncode = rc
            stdout = "".join(out_lines)
            stderr = ""
        return R()

    def which(n: str) -> bool:
        return run(f"bash -lc 'command -v {shlex.quote(n)} >/dev/null 2>&1'").returncode == 0

    def sanitize_explicit(t: str) -> str:
        out, saw = [], False
        for line in (t or "").splitlines():
            line = line.strip()
            if not line or line.startswith("#"): continue
            if line.startswith("prefix:"): continue
            if line == "@EXPLICIT":
                saw = True; out.append(line); continue
            if line.startswith(("http://","https://","ftp://","file://")):
                out.append(line)
        if not saw: out.insert(0, "@EXPLICIT")
        return "\n".join(out) + "\n"

    def create_from_explicit_text(dest_prefix: str, explicit_text: str):
        explicit_text = sanitize_explicit(explicit_text)
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            tf.write(explicit_text); spec = tf.name
        try:
            _emit("reproduce", f"micromamba create from explicit -> {dest_prefix}")
            r = run([micromamba_bin, "create", "-y", "-p", dest_prefix, "--file", spec], popen=True, stream_tag="reproduce")
            return r.returncode == 0, (r.stdout or ""), (r.stderr or "")
        finally:
            try: os.unlink(spec)
            except Exception: pass

    def list_explicit_for_prefix(prefix: str):
        r = run([micromamba_bin, "list", "-p", prefix, "--explicit"])
        if r.returncode != 0: return False, "", r.stderr
        return True, sanitize_explicit(r.stdout), ""

    def explicit_via_temp_extract(arch_path: str, top_name: str):
        temp_base = None
        try:
            if not os.path.isfile(arch_path):
                return (False, "", "[explicit_via_temp] archive missing")
            if not which("lz4"):
                return (False, "", "[explicit_via_temp] lz4 CLI missing")
            temp_base = tempfile.mkdtemp(prefix=f"lz4-explicit-{top_name}-", dir=tmp_root)
            temp_parent = os.path.join(temp_base, "root"); os.makedirs(temp_parent, exist_ok=True)
            r = run(f"{LZ4_DECOMPRESS} {shlex.quote(arch_path)} | tar -xf - -C {shlex.quote(temp_parent)}", popen=True, stream_tag="extract_lz4")
            if r.returncode != 0:
                return (False, "", r.stderr or r.stdout or "[explicit_via_temp] extract failed")
            tmp_env = os.path.join(temp_parent, top_name)
            okx, ex, _ = list_explicit_for_prefix(tmp_env)
            if not okx:
                return (False, "", "[explicit_via_temp] micromamba list --explicit failed")
            return (True, ex, "")
        except Exception as e:
            return (False, "", f"[explicit_via_temp] unexpected: {e}")
        finally:
            try:
                if temp_base:
                    shutil.rmtree(temp_base, ignore_errors=True)
            except Exception:
                pass

    def get_installed_versions(prefix: str, names: list, python_cmd: str = None) -> dict:
        if not names: return {}
        pycode = (
            "import json, importlib, importlib.metadata as im\n"
            "names = " + repr(names) + "\n"
            "out = {}\n"
            "for n in names:\n"
            "  v=None\n"
            "  try:\n"
            "    v=im.version(n)\n"
            "  except Exception:\n"
            "    try:\n"
            "      m=__import__(n)\n"
            "      v=getattr(m,'__version__',None)\n"
            "    except Exception:\n"
            "      v=None\n"
            "  out[n]=v\n"
            "print(json.dumps(out))\n"
        )
        if python_cmd:
            r = run([python_cmd, "-c", pycode])
        else:
            r = run([micromamba_bin, "run", "-p", prefix, "python", "-c", pycode])
        if r.returncode == 0 and r.stdout.strip():
            try:
                data = json.loads(r.stdout.strip())
                return {k: (v if isinstance(v, str) else None) for k, v in data.items()}
            except Exception:
                return {}
        return {}

    def try_mount_sqsh(sqsh_path: str):
        lower = pathlib.Path(tmp_root) / f"sqsh-lower-{int(time.time()*1000)}"
        lower.mkdir(parents=True, exist_ok=True)
        umount_cmds = []

        def _log(prefix, r):
            logs.append(f"[SQSH] {prefix}: rc={r.returncode} "
                        f"stdout={r.stdout.strip()!r} stderr={r.stderr.strip()!r}\n")

        if which("squashfuse"):
            r = run(["squashfuse", "-o", "ro", sqsh_path, str(lower)])
            if r.returncode == 0:
                umount_cmds.append(["fusermount", "-u", str(lower)])
                umount_cmds.append(["umount", str(lower)])
                return True, str(lower), umount_cmds
            else:
                _log("squashfuse failed", r)
        r = run(["mount", "-t", "squashfs", "-o", "loop,ro", sqsh_path, str(lower)])
        if r.returncode == 0:
            umount_cmds.append(["umount", str(lower)])
            return True, str(lower), umount_cmds
        else:
            _log("kernel mount failed", r)
        shutil.rmtree(lower, ignore_errors=True)
        return False, "", []

    def diag_squash_support():
        try:
            logs.append("\n[PREFLIGHT FUSE/SQUASH] starting checks...\n")
            have_sqfuse = which("squashfuse")
            have_mksq   = which("mksquashfs")
            have_lz4    = which("lz4")
            logs.append(f"[PREFLIGHT] squashfuse: {have_sqfuse} | mksquashfs: {have_mksq} | lz4: {have_lz4}\n")
            r = run("bash -lc 'ls -l /dev/fuse 2>/dev/null || true'")
            logs.append(f"[PREFLIGHT] /dev/fuse: {r.stdout.strip() or 'absent'}\n")
            r = run("bash -lc 'id -u; id -nG || true'")
            logs.append(f"[PREFLIGHT] uid/groups: {r.stdout.strip()}\n")
            r = run("bash -lc 'cat /proc/filesystems | grep -w squashfs || true'")
            logs.append(f"[PREFLIGHT] kernel squashfs: {'present' if r.stdout.strip() else 'missing'}\n")
            if have_sqfuse:
                r = run(["squashfuse", "-V"])
                logs.append(f"[PREFLIGHT] squashfuse -V: rc={r.returncode} {r.stdout.strip() or r.stderr.strip()}\n")
            if not have_sqfuse:
                logs.append("[PREFLIGHT] note: squashfuse absent → fallback kernel mount only.\n")
        except Exception as e:
            logs.append(f"[PREFLIGHT] unexpected error: {e}\n")

    # --- Trouver une golden EXACT existante à partir des seuls noms (sans versions)
    def _existing_exact_for_names(root, pyver, names):
        want = sorted({n.lower() for n in names})
        try:
            for fn in os.listdir(root):
                if not fn.endswith(SQUASHFS_EXT):
                    continue
                stem = fn[:-len(SQUASHFS_EXT)]  # retirer .sqsh
                m = re.match(rf"^py-{re.escape(pyver)}\[(.+)\]$", stem)
                if not m:
                    continue
                parts = [p.strip() for p in m.group(1).split(",") if p.strip()]
                keys  = [re.split(r"\s+", p)[0].lower() for p in parts]  # "pkg ver" -> "pkg"
                if sorted(set(keys)) == want:
                    return stem
        except Exception:
            pass
        return None

    def pack_clone_to_sqsh(clone_prefix: str, target_env_name: str, dst_sqsh_path: str):
        if not which("mksquashfs"):
            return False, "[publish_sqsh] mksquashfs missing"
        parent = os.path.dirname(clone_prefix)
        base   = os.path.basename(clone_prefix)
        tmp_sq = dst_sqsh_path + ".tmp"
        cmd = [
            "mksquashfs", base, tmp_sq,
            "-noappend", "-comp", SQUASHFS_COMP, "-all-root",
            "-no-progress", "-quiet",
            "-processors", str(SQUASHFS_JOBS),
            "-root-becomes", target_env_name
        ]
        r = run(["bash", "-lc", f"cd {shlex.quote(parent)} && " + " ".join(map(shlex.quote, cmd))], popen=True, stream_tag="publish_sqsh")
        if r.returncode != 0:
            if os.path.exists(tmp_sq): os.remove(tmp_sq)
            return False, r.stderr or r.stdout or "[publish_sqsh] failed"
        os.replace(tmp_sq, dst_sqsh_path)
        return True, f"sqsh -> {dst_sqsh_path}"

    def pack_clone_to_nas_lz4(clone_prefix: str, target_env_name: str, dst_arch_path: str):
        if not which("lz4"): return False, "[publish_lz4] lz4 missing"
        parent = os.path.dirname(clone_prefix)
        base   = os.path.basename(clone_prefix)
        tmp_arch = dst_arch_path + ".tmp"
        cmd = (
            f"tar -cf - --numeric-owner --hard-dereference "
            f"--transform='s|^{shlex.quote(base)}|{shlex.quote(target_env_name)}|' "
            f"-C {shlex.quote(parent)} {shlex.quote(base)} "
            f"| {LZ4_COMPRESS} > {shlex.quote(tmp_arch)}"
        )
        r = run(cmd, popen=True, stream_tag="publish_lz4")
        if r.returncode != 0:
            if os.path.exists(tmp_arch): os.remove(tmp_arch)
            return False, r.stderr or r.stdout or "[publish_lz4] failed"
        os.replace(tmp_arch, dst_arch_path)
        return True, f"lz4 -> {dst_arch_path}"


    # ====== Helpers de résolution de fichiers (NEW + RESOLVEUR) ======
    _RESOLVER_URL = os.environ.get("SK_SHIM_RESOLVER", "").strip()
    _RESOLVER_KEY = os.environ.get("SK_SHIM_API_KEY", "").strip()
    try:
        _MAX_DL = int(os.environ.get("SK_MAX_DOWNLOAD_BYTES", "").strip() or "0") or None
    except Exception:
        _MAX_DL = None

    # ===== Materialization target (où déposer les fichiers résolus) =====
    # Par défaut: <tmp_root>/materialized ; surcharge possible via SK_MATERIAL_ROOT
    MATERIAL_ROOT_EFF = os.environ.get("SK_MATERIAL_ROOT", os.path.join(tmp_root, "materialized"))

    def _sanitize_rel(rel: str) -> str:
        rel = (rel or "").replace("\\", "/").lstrip("/")
        rel = re.sub(r"(\.\./|/\.{2,})", "", rel)  # no traversal
        parts = [re.sub(r"[^A-Za-z0-9._-]", "_", p) for p in rel.split("/") if p]
        return "/".join(parts)

    def _logical_to_rel(logical: str) -> str:
        if logical.startswith(("tmp/", "public/", "private/")):
            bucket, key = logical.split("/", 1)
            return f"{bucket}/{_sanitize_rel(key)}"
        if logical.startswith("s3://"):
            m = re.match(r"^s3://([^/]+)/(.*)$", logical)
            if not m: raise ValueError(f"invalid s3 uri: {logical}")
            bucket, key = m.group(1), m.group(2)
            return f"{bucket}/{_sanitize_rel(key)}"
        raise ValueError(f"unsupported logical for materialization: {logical}")

    def _materialize_target(logical: str) -> str:
        rel = _logical_to_rel(logical)
        dst = os.path.join(MATERIAL_ROOT_EFF, rel)
        pathlib.Path(os.path.dirname(dst)).mkdir(parents=True, exist_ok=True)
        return dst

    def _link_or_copy(src: str, dst: str):
        if os.path.exists(dst):
            return
        try:
            os.link(src, dst); return
        except Exception:
            pass
        try:
            os.symlink(src, dst); return
        except Exception:
            pass
        shutil.copy2(src, dst)

    def _http_json_get(url: str, params: dict[str,str] | None = None, headers: dict[str,str] | None = None) -> dict:
        # stdlib only (pas de dépendance requests)
        import urllib.parse, urllib.request, json as _json
        qs = "?" + urllib.parse.urlencode(params or {}) if params else ""
        req = urllib.request.Request(url + qs, method="GET")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
        return _json.loads(body.decode("utf-8"))

    def _download_url_to(dst_path: str, url: str):
        # Télécharge via stdlib; applique une éventuelle limite de taille
        import urllib.request
        _safe_mkdir(os.path.dirname(dst_path))
        read_total = 0
        with urllib.request.urlopen(url, timeout=180) as r, open(dst_path, "wb") as f:
            while True:
                chunk = r.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                read_total += len(chunk)
                if _MAX_DL is not None and read_total > _MAX_DL:
                    raise RuntimeError(f"download exceeds SK_MAX_DOWNLOAD_BYTES ({_MAX_DL} bytes)")
        return dst_path

    def _resolve_via_resolver(logical_path: str) -> str:
        """
        Appelle le sidecar /resolve pour logical_path.
        - Si 'local_path' → lie/copier vers MATERIAL_ROOT_EFF/<logical>.
        - Si 'url' → télécharge directement vers MATERIAL_ROOT_EFF/<logical>.
        Retourne le chemin local matérialisé.
        """
        if not _RESOLVER_URL:
            raise RuntimeError("resolver not configured (SK_SHIM_RESOLVER empty)")

        headers = {}
        if _RESOLVER_KEY:
            headers["X-API-Key"] = _RESOLVER_KEY
            headers["Authorization"] = f"Bearer {_RESOLVER_KEY}"

        data = _http_json_get(_RESOLVER_URL, params={"path": logical_path}, headers=headers)
        dst = _materialize_target(logical_path)

        lp = (data.get("local_path") or "").strip()
        if lp:
            _emit("file_resolved", f"resolver local_path: {lp}", data={"path": lp})
            _link_or_copy(lp, dst)
            return dst

        url = (data.get("url") or "").strip()
        if url:
            if os.path.exists(dst):
                _emit("download", f"materialized cache hit: {dst}", kind="event", data={"path": dst})
                return dst
            _emit("download", "resolver url -> materialized", kind="phase", data={"url": url, "dst": dst})
            _download_url_to(dst, url)
            _emit("download_done", f"resolver url -> {dst}", data={"path": dst})
            return dst

        raise RuntimeError("resolver returned neither local_path nor url")
    
    def _remap_path(p: str) -> str:
        for src, dst in PATH_REMAPPINGS:
            if p.startswith(src + "/") or p == src:
                return p.replace(src, dst, 1)
        return p

    def _is_allowed_path(p: str) -> bool:
        return any(p == pref or p.startswith(pref.rstrip("/") + "/") for pref in ALLOWED_PATH_PREFIXES)

    def _safe_mkdir(path: str):
        pathlib.Path(path).mkdir(parents=True, exist_ok=True)

    def _cache_target_for(uri: str, force_name: str | None = None) -> str:
        # clé de cache = sha1(uri)
        h = hashlib.sha1(uri.encode("utf-8")).hexdigest()
        base = pathlib.Path(FILECACHE_ROOT) / h
        _safe_mkdir(base)
        if force_name:
            return str(base / force_name)
        # nom par défaut : dernière composante non vide
        name = next((seg for seg in uri.rstrip("/").split("/") if seg), "payload.bin")
        return str(base / name)

    def _s3_download(s3_uri: str, dst_path: str) -> tuple[bool, str]:
        """
        Télécharge s3://bucket/key vers dst_path via boto3 si dispo, sinon via 'aws s3 cp' si présent.
        """
        # Try boto3
        try:
            import boto3
            from botocore.exceptions import BotoCoreError, ClientError
            m = re.match(r"^s3://([^/]+)/(.+)$", s3_uri)
            if not m:
                return False, f"invalid s3 uri: {s3_uri}"
            bucket, key = m.group(1), m.group(2)
            _safe_mkdir(os.path.dirname(dst_path))
            _emit("download", f"s3 get (boto3) {s3_uri} -> {dst_path}", kind="phase")
            s3 = boto3.client("s3")
            # progress simple (taille inconnue si pas de head)
            try:
                meta = s3.head_object(Bucket=bucket, Key=key)
                total = int(meta.get("ContentLength", 0))
            except Exception:
                total = 0

            downloaded = 0
            def cb(bytes_amount):
                nonlocal downloaded
                downloaded += bytes_amount
                if total:
                    _emit("download", f"{s3_uri} {downloaded}/{total}", kind="event", data={"bytes": downloaded, "total": total})
                else:
                    _emit("download", f"{s3_uri} +{bytes_amount}B", kind="event", data={"bytes": downloaded})

            try:
                s3.download_file(Bucket=bucket, Key=key, Filename=dst_path, Callback=cb)
            except (BotoCoreError, ClientError) as e:
                return False, f"boto3 download failed: {e}"
            return True, "ok"
        except Exception:
            pass

        # Try AWS CLI
        if which("aws"):
            _safe_mkdir(os.path.dirname(dst_path))
            _emit("download", f"s3 get (awscli) {s3_uri} -> {dst_path}", kind="phase")
            r = run(["aws", "s3", "cp", s3_uri, dst_path], popen=True, stream_tag="download")
            if r.returncode == 0:
                return True, "ok"
            return False, r.stderr or r.stdout or "aws s3 cp failed"

        return False, "no boto3 nor aws cli available to fetch s3 objects"

    def _resolve_file_marker(marker) -> str:
        """
        Resolve un marqueur de fichier en chemin local lisible par main().
        Supporte :
          - {"kind":"path","path":"/mnt/nas/..."}
          - {"kind":"s3","url":"s3://bucket/key","filename":"optional"}
          - {"kind":"tmp|public|private","path":"dir/file.ext"}  (via résolveur)
          - chaîne "skpath:/mnt/nas/..." (alias)
          - chaîne "s3://bucket/key" (alias)
          - chaîne "tmp/...|public/...|private/..." (via résolveur)
        Retourne le chemin local.
        """
        # Alias string
        if isinstance(marker, str):
            # Chemins logiques -> résolveur si configuré
            if marker.startswith(("tmp/", "public/", "private/")):
                if _RESOLVER_URL:
                    return _resolve_via_resolver(marker)
                else:
                    raise RuntimeError("logical path requires resolver (set SK_SHIM_RESOLVER)")
            if marker.startswith("skpath:"):
                p = marker[len("skpath:"):]
                p = _remap_path(p)
                if not _is_allowed_path(p):
                    raise ValueError(f"path not allowed by whitelist: {p}")
                if not os.path.exists(p):
                    raise FileNotFoundError(f"path not found: {p}")
                _emit("file_resolved", f"local path (alias): {p}", data={"path": p})
                return p
            if marker.startswith("s3://"):
                uri = marker
                # 1) essai via résolveur (produira un chemin matérialisé grâce au patch)
                if _RESOLVER_URL:
                    try:
                        return _resolve_via_resolver(uri)
                    except Exception as e:
                        logs.append(f"[RESOLVER WARN] {e}\n")
                # 2) fallback direct S3 -> chemin matérialisé
                dst = _materialize_target(uri)
                if os.path.exists(dst):
                    _emit("download", f"materialized cache hit: {dst}", kind="event", data={"path": dst})
                    return dst
                ok, msg = _s3_download(uri, dst)
                if not ok:
                    raise RuntimeError(msg)
                _emit("download_done", f"{uri} -> {dst}", data={"path": dst})
                return dst
            
            return marker  # string normal

        # Objet dict
        if isinstance(marker, dict):
            kind = (marker.get("kind") or "").lower().strip()
            if kind == "path":
                p = str(marker.get("path") or "")
                if not p:
                    raise ValueError("kind=path requires 'path'")
                p = _remap_path(p)
                if not _is_allowed_path(p):
                    raise ValueError(f"path not allowed by whitelist: {p}")
                if not os.path.exists(p):
                    raise FileNotFoundError(f"path not found: {p}")
                try:
                    size = os.path.getsize(p)
                except Exception:
                    size = None
                _emit("file_resolved", f"local path: {p}", data={"path": p, "size": size})
                return p
            if kind in ("tmp", "public", "private"):
                sub = str(marker.get("path") or "").lstrip("/")
                logical = f"{kind}/{sub}" if sub else kind
                if not _RESOLVER_URL:
                    raise RuntimeError("logical kind requires resolver (set SK_SHIM_RESOLVER)")
                return _resolve_via_resolver(logical)
            if kind in ("s3", "url"):
                uri = str(marker.get("url") or "")
                if not uri.startswith("s3://"):
                    raise ValueError("kind=s3 expects url like s3://bucket/key")
                dst = _materialize_target(uri)
                if os.path.exists(dst):
                    _emit("download", f"materialized cache hit: {dst}", kind="event", data={"path": dst})
                    return dst
                ok, msg = _s3_download(uri, dst)
                if not ok:
                    raise RuntimeError(msg)
                sha_want = marker.get("sha256")
                if sha_want:
                    h = hashlib.sha256()
                    with open(dst, "rb") as f:
                        for chunk in iter(lambda: f.read(1024 * 1024), b""):
                            h.update(chunk)
                    if h.hexdigest().lower() != str(sha_want).lower():
                        raise RuntimeError("sha256 mismatch after s3 download")
                _emit("download_done", f"{uri} -> {dst}", data={"path": dst})
                return dst
        return marker

    def _resolve_file_args(args_list, kwargs_map):
        """
        Parcourt args/kwargs et remplace tout marqueur de fichier par un chemin local.
        """
        def _walk(x):
            if isinstance(x, (list, tuple)):
                return type(x)(_walk(v) for v in x)
            if isinstance(x, dict):
                # heuristique : si 'kind' présent, tente résolution directe
                if "kind" in x or (len(x) == 1 and next(iter(x.keys()), "").startswith("sk")):
                    try:
                        return _resolve_file_marker(x)
                    except Exception:
                        # si échec, continue le walk classique pour ne rien casser
                        pass
                # walk profond
                return {k: _walk(v) for k, v in x.items()}
            # strings alias
            if isinstance(x, str) and (
                x.startswith("skpath:") or
                x.startswith("s3://") or
                x.startswith(("tmp/", "public/", "private/"))
            ):
                return _resolve_file_marker(x)
            return x

        resolved_args = _walk(args_list)
        resolved_kwargs = _walk(kwargs_map)
        return resolved_args, resolved_kwargs

    # ====== PIPELINE ======
    perf, logs = {}, []
    t0 = time.perf_counter()
    _emit("start", f"job start (py={pyver}, reqs={reqs})")

    pathlib.Path(env_root).mkdir(parents=True, exist_ok=True)
    pathlib.Path(tmp_root).mkdir(parents=True, exist_ok=True)
    pathlib.Path(golden_root).mkdir(parents=True, exist_ok=True)
    pathlib.Path(FILECACHE_ROOT).mkdir(parents=True, exist_ok=True)
    pathlib.Path(MATERIAL_ROOT_EFF).mkdir(parents=True, exist_ok=True)

    preflight_errors = []
    if publish_after_run and publish_mode in ("explicit+sqsh", "all"):
        if not which("mksquashfs"):
            preflight_errors.append("mksquashfs (squashfs-tools) is missing in this image.")
    if publish_after_run and publish_mode in ("explicit+lz4", "all"):
        if not which("lz4"):
            preflight_errors.append("lz4 CLI is missing in this image.")
    if preflight_errors:
        logs.append("[PREFLIGHT WARN] " + " | ".join(preflight_errors) + "\n")
    _emit("preflight", "tools check done")

    dep_names, exact_asked = _parse_reqs(reqs)
    golden_base = f"py-{pyver}"
    exact_guess = _golden_exact_name_from_versions(pyver, exact_asked) if dep_names and len(exact_asked)==len(dep_names) else None

    exact_guess = _golden_exact_name_from_versions(pyver, exact_asked) if dep_names and len(exact_asked)==len(dep_names) else None
    # Reqs sans versions -> tenter une golden EXACT déjà présente pour ce set de paquets
    if not exact_guess and dep_names and (len(exact_asked) != len(dep_names)):
        g2 = _existing_exact_for_names(golden_root, pyver, dep_names)
        if g2:
            exact_guess = g2
            _emit("bootstrap", f"found existing exact by names → {g2}", kind="event")

    def side_exp(root, name): return os.path.join(root, f"{name}.explicit.txt")
    def arch_path(root, name): return os.path.join(root, f"{name}{ARCH_EXT}")
    def sqsh_path(root, name): return os.path.join(root, f"{name}{SQUASHFS_EXT}")

    rid = os.environ.get("RAY_JOB_ID") or f"pid{os.getpid()}-{int(time.time())}"
    clone_prefix = os.path.join(env_root, f"clone-py-{pyver}-{'-'.join(dep_names) or 'base'}-{rid}")

    mounted = False
    lower_mount = ""
    umount_cmds = []
    chosen = None
    prefix_for_run = None

    diag_squash_support()

    is_sqsh_fastpath = False
    python_exe = None

    # Helpers internes de décision heavy pack
    def _wants_heavy_pack(mode: str) -> bool:
        return mode in ("explicit+lz4", "explicit+sqsh", "all")

    explicit_before_text = None
    clean_pre_prefix = None   # prefix propre (jamais exécuté) construit AVANT run
    clean_post_prefix = None  # prefix propre (jamais exécuté) construit APRÈS run si env changé

    # --- POST-RUN FINALIZER (garanti même en cas d’erreur) -------------------
    bundle_dir_path = None  # fixé si on extrait un bundle zip

    def _safe_rmtree(p: str):
        try:
            if p and os.path.exists(p):
                shutil.rmtree(p, ignore_errors=True)
        except Exception:
            pass

    def _is_mount(p: str) -> bool:
        try:
            return os.path.ismount(p)
        except Exception:
            return False

    def _try_umount(p: str):
        try:
            if not p:
                return
            # double tentative (fusermount puis umount)
            run(["bash","-lc", f"fusermount -u {shlex.quote(p)} 2>/dev/null || true"], log=False)
            run(["bash","-lc", f"umount {shlex.quote(p)} 2>/dev/null || true"], log=False)
        except Exception:
            pass

    def _older_than(path: str, sec: int) -> bool:
        try:
            return (time.time() - os.path.getmtime(path)) > sec
        except Exception:
            return True

    def _postrun_scoped_cleanup():
        # 1) umount du lower mount et purge du dossier
        if lower_mount:
            _try_umount(lower_mount)
            if not _is_mount(lower_mount):
                _safe_rmtree(lower_mount)
        # 2) prefixes conda temporaires (clone, etc.)
        for pth in (clone_prefix,):
            if pth and os.path.isdir(pth):
                _safe_rmtree(pth)
        # 3) caches nommés par RID
        job_scoped = [
            os.path.join(tmp_root, f"cache-{rid}"),
            os.path.join(tmp_root, f"mpl-{rid}"),
            os.path.join(tmp_root, f"pip-{rid}"),
            os.path.join(tmp_root, f"numba-{rid}"),
            os.path.join(tmp_root, f"hf-{rid}"),
            os.path.join(tmp_root, f"home-{rid}"),
        ]
        for p in job_scoped:
            _safe_rmtree(p)
        # 4) dossier du bundle (si extrait)
        if bundle_dir_path and os.path.isdir(bundle_dir_path):
            _safe_rmtree(bundle_dir_path)
        # 5) prefixes propres pré/post-run
        for pth in (clean_pre_prefix, clean_post_prefix):
            if pth and os.path.isdir(pth):
                _safe_rmtree(pth)
        # Note: filecache/materialized conservés par défaut (perf). Purge possible en aggressive.

    def _postrun_aggressive_cleanup():
        # Globs forts – similaires à cluster_clean_workers.py
        aggr_globs = [
            "/tmp/sqsh-lower-*",
            "/tmp/lz4-explicit-*",
            "/tmp/repack-*",
            "/tmp/prepack-*",
            "/tmp/home-*",
            "/tmp/mpl-*",
            "/tmp/pip-*",
            "/tmp/numba-*",
            "/tmp/hf-*",
        ]
        for pat in aggr_globs:
            for path in __import__("glob").glob(pat):
                if _older_than(path, POSTRUN_MAX_GLOB_AGE_S):
                    if _is_mount(path):
                        _try_umount(path)
                    _safe_rmtree(path)
        # Optionnel: purge filecache/materialized si KEEP_FILECACHE=0 (pas activé ici par défaut)

    def _finalize_and_return(payload: dict):
        # Toujours tenter les umounts planifiés
        try:
            for c in umount_cmds:
                run(c, log=False)
        except Exception:
            pass
        # Tentatives d'enlever les prefixes conda s'ils existent encore
        try:
            if cleanup and os.path.isdir(clone_prefix) and (not mounted):
                _ = subprocess.run([micromamba_bin, "env", "remove", "-y", "-p", clone_prefix],
                                   capture_output=True, text=True)
        except Exception:
            pass
        for pth in (clean_pre_prefix, clean_post_prefix):
            try:
                if cleanup and pth and os.path.isdir(pth):
                    _ = subprocess.run([micromamba_bin, "env", "remove", "-y", "-p", pth],
                                       capture_output=True, text=True)
            except Exception:
                pass
        # Nettoyages « scoped » (+ aggressive si demandé)
        try:
            _postrun_scoped_cleanup()
            if POSTRUN_CLEAN_MODE == "aggressive":
                _postrun_aggressive_cleanup()
        except Exception as e:
            try:
                logs.append(f"[POSTRUN CLEAN] error: {e}\n")
            except Exception:
                pass
        # Finalise timings/evt
        try:
            perf["total_in_worker_s"] = time.perf_counter() - t0
            _emit("post_clean", "done")
        except Exception:
            pass

        # === Normalisation finale des sorties (cap + redaction) ===
        try:
            # 1) Logs complets → clip
            full = "".join(logs)
            full = _clip(full, LOGS_MAX_CHARS, "logs")
            payload["stdout"] = full
        except Exception:
            pass

        try:
            # 2) result_stdout → redaction content_b64 + clip
            if isinstance(payload.get("result_stdout"), str):
                try:
                    payload["result_stdout"] = _redact_sk_ret(payload["result_stdout"])
                except Exception:
                    pass
                payload["result_stdout"] = _clip(payload["result_stdout"], RESULT_MAX_CHARS, "result")
        except Exception:
            pass
        return payload

    if exact_guess:
        _emit("bootstrap", f"try EXACT(sqsh): {exact_guess}")
        sq_guess = sqsh_path(golden_root, exact_guess)
        if os.path.isfile(sq_guess):
            okm, lower_mount, umount_cmds = try_mount_sqsh(sq_guess)
            if okm:
                mounted = True
                chosen = ("EXACT(sqsh)", None)
                publish_after_run = False

                def _pick_prefix_from_mount(root, expected_name):
                    if expected_name:
                        cand = os.path.join(root, expected_name)
                        if os.path.isdir(cand):
                            logs.append(f"[SQSH] using expected dir: {cand}\n")
                            return cand
                    if os.path.isfile(os.path.join(root, "bin", "python")):
                        logs.append(f"[SQSH] using mount root (bin/python found): {root}\n")
                        return root
                    try:
                        entries = sorted(os.listdir(root))
                        logs.append(f"[SQSH] root entries: {entries}\n")
                        candidates = []
                        for name in entries:
                            p = os.path.join(root, name)
                            if os.path.isdir(p) and os.path.isfile(os.path.join(p, "bin", "python")):
                                candidates.append(p)
                        if len(candidates) == 1:
                            logs.append(f"[SQSH] inferred env dir: {candidates[0]}\n")
                            return candidates[0]
                        elif len(candidates) > 1:
                            logs.append(f"[SQSH] multiple env-like dirs found, picking first: {candidates}\n")
                            return candidates[0]
                    except Exception as e:
                        logs.append(f"[SQSH] scan mount root failed: {e}\n")
                    fallback = os.path.join(root, expected_name) if expected_name else root
                    logs.append(f"[SQSH] fallback prefix: {fallback}\n")
                    return fallback

                prefix_for_run = _pick_prefix_from_mount(lower_mount, exact_guess)

                is_sqsh_fastpath = True
                python_exe = os.path.join(prefix_for_run, "bin", "python")
                publish_after_run = False
                _emit("bootstrap", "EXACT(sqsh) mounted", data={"prefix": prefix_for_run})

                # Si l'image EXACT ne contient pas toutes les deps requises,
                # on clone en RW pour pouvoir installer & republier.
                need_install = False
                if dep_names:
                    try:
                        _inst_in_mount = get_installed_versions(prefix_for_run, dep_names, python_exe)
                    except Exception:
                        _inst_in_mount = {}
                    for d in dep_names:
                        want = exact_asked.get(d)
                        have = _inst_in_mount.get(d)
                        if have is None or (want and have != want):
                            need_install = True
                            break
                if need_install:
                    t = time.perf_counter()
                    logs.append(f"--- CLONE from EXACT(sqsh) {prefix_for_run} -> {clone_prefix}\n")
                    _emit("clone_from_sqsh", f"{prefix_for_run} -> {clone_prefix}", kind="phase")
                    r = run([micromamba_bin, "create", "-y", "-p", clone_prefix, "--clone", prefix_for_run],
                            popen=True, stream_tag="clone_from_sqsh")
                    perf["clone_from_sqsh_s"] = time.perf_counter() - t
                    if r.returncode != 0:
                        logs.append(r.stderr or "[clone_from_sqsh] failed\n")
                    else:
                        chosen = ("EXACT(sqsh+clone)", None)
                        prefix_for_run = clone_prefix
                        python_exe = None
                        is_sqsh_fastpath = False
                        publish_after_run = True  # republier l'image enrichie
                else:
                    publish_after_run = False  # fast-path silencieux

    # --- BASE(sqsh) fast bootstrap ---
    if not chosen:
        base_sq = sqsh_path(golden_root, golden_base)
        if os.path.isfile(base_sq):
            _emit("bootstrap", f"try BASE(sqsh): {golden_base}")
            okm, lower_mount, umount_cmds = try_mount_sqsh(base_sq)
            if okm:
                mounted = True

                def _pick_env(root, expected):
                    cand = os.path.join(root, expected)
                    if os.path.isdir(cand): return cand
                    if os.path.isfile(os.path.join(root, "bin", "python")): return root
                    try:
                        for name in sorted(os.listdir(root)):
                            p = os.path.join(root, name)
                            if os.path.isdir(p) and os.path.isfile(os.path.join(p, "bin", "python")):
                                return p
                    except Exception:
                        pass
                    return cand

                ro_prefix = _pick_env(lower_mount, golden_base)

                # 🚀 FAST-PATH: si AUCUNE dep demandée, ne clone pas, exécute in-place
                if not dep_names:
                    chosen = ("BASE(sqsh)", None)
                    prefix_for_run = ro_prefix
                    is_sqsh_fastpath = True
                    python_exe = os.path.join(prefix_for_run, "bin", "python")
                    publish_after_run = False  # rien n’a changé
                    _emit("bootstrap", "BASE(sqsh) fastpath (no deps)", data={"prefix": prefix_for_run})
                else:
                    # sinon, comportement existant: clone RW
                    t = time.perf_counter()
                    logs.append(f"--- CLONE from BASE(sqsh) {ro_prefix} -> {clone_prefix}\n")
                    _emit("clone_from_sqsh", f"{ro_prefix} -> {clone_prefix}", kind="phase")
                    r = run([micromamba_bin, "create", "-y", "-p", clone_prefix, "--clone", ro_prefix],
                            popen=True, stream_tag="clone_from_sqsh")
                    perf["clone_from_sqsh_s"] = time.perf_counter() - t
                    logs.append(getattr(r, "stdout", ""))
                    if r.returncode != 0:
                        logs.append(r.stderr or "[clone_from_sqsh] failed\n")
                        for c in umount_cmds: run(c, log=False)
                    else:
                        chosen = ("BASE(sqsh+clone)", None)
                        prefix_for_run = clone_prefix

    def reproduce_from_explicit(explicit_text: str, tag: str):
        t = time.perf_counter()
        logs.append(f"--- REPRODUCE from {tag} explicit -> {clone_prefix}\n")
        _emit("reproduce", f"{tag} -> {clone_prefix}", kind="phase")
        okc, out, err = create_from_explicit_text(clone_prefix, explicit_text)
        perf["reproduce_s"] = time.perf_counter() - t
        logs.append(out);  return okc, err

    if not chosen:
        if exact_guess:
            ss = side_exp(golden_root, exact_guess)
            if os.path.isfile(ss):
                chosen = ("EXACT(sidecar)", pathlib.Path(ss).read_text())
            if not chosen:
                aa = arch_path(golden_root, exact_guess)
                if os.path.isfile(aa):
                    okx, ex, e = explicit_via_temp_extract(aa, exact_guess)
                    if okx: chosen = ("EXACT(archive)", ex)
                    else: logs.append(f"[WARN] explicit via EXACT(archive) failed: {e}\n")

        if not chosen:
            base_ss = side_exp(golden_root, golden_base)
            if os.path.isfile(base_ss):
                chosen = ("BASE(sidecar)", pathlib.Path(base_ss).read_text())
            if not chosen:
                base_aa = arch_path(golden_root, golden_base)
                if os.path.isfile(base_aa):
                    okx, ex, e = explicit_via_temp_extract(base_aa, golden_base)
                    if okx: chosen = ("BASE(archive)", ex)
                    else: logs.append(f"[WARN] explicit via BASE(archive) failed: {e}\n")

        if not chosen:
            t = time.perf_counter()
            base_local = os.path.join(env_root, f"base-{golden_base}-{rid}")
            logs.append(f"--- CREATE local BASE: {base_local} (python={pyver})\n")
            _emit("create_base", f"{base_local}", kind="phase")
            r = run([micromamba_bin, "create", "-p", base_local, "-y",
                     "-c", "conda-forge", "--strict-channel-priority", f"python={pyver}", "pip"], popen=True, stream_tag="create_base")
            perf["create_base_s"] = time.perf_counter() - t
            logs.append(r.stdout)
            if r.returncode != 0:
                _emit("error", "[create_base] failed")
                return _finalize_and_return({"ok": False, "stderr": f"[create_base] {r.stderr}", "stdout": "".join(logs),
                        "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"})
            okx, ex, _ = list_explicit_for_prefix(base_local)
            if not okx:
                _emit("error", "[list_explicit_base_local] failed")
                return _finalize_and_return({"ok": False, "stderr": "[list_explicit_base_local] failed", "stdout": "".join(logs),
                        "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"})
            run([micromamba_bin, "env", "remove", "-y", "-p", base_local])
            chosen = ("BASE(created)", ex)

        tag, explicit_text = chosen
        ok, err = reproduce_from_explicit(explicit_text, tag)
        if not ok:
            _emit("error", f"[reproduce_from_{tag}] failed")
            return _finalize_and_return({"ok": False, "stderr": err or f"[reproduce_from_{tag}] failed",
                    "stdout": "".join(logs), "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"})
        
        
        prefix_for_run = clone_prefix

    _emit("select", f"{chosen[0] if chosen else 'CREATE/EXPLICIT'}", data={"prefix": prefix_for_run})

    pip_used = False
    did_install = False
    if dep_names and not is_sqsh_fastpath:
        #_emit("debug", f"[DEBUG] Install gate: dep_names={dep_names}, chosen={chosen[0]}, "
        #            f"is_sqsh_fastpath={is_sqsh_fastpath}, prefix={prefix_for_run}", kind="log")
        if dep_names:
            conda_specs = [tok.replace("==","=") for tok in shlex.split(reqs)]
            t = time.perf_counter()
            logs.append(f"\n--- TRY conda-forge install into prefix: {conda_specs}\n")
            _emit("install_deps", f"conda-forge {conda_specs}", kind="phase")
            r = run([micromamba_bin, "install", "-y", "-p", prefix_for_run,
                     "-c", "conda-forge", "--strict-channel-priority"] + conda_specs,
                    popen=True, stream_tag="install_deps")
            perf["install_deps_s"] = time.perf_counter() - t
            logs.append(getattr(r, "stdout", ""))
            if r.returncode != 0:
                t = time.perf_counter()
                logs.append(f"\n--- FALLBACK pip install into prefix: {reqs}\n")
                _emit("install_deps", "conda failed, fallback pip", kind="event")
                r = run([micromamba_bin, "run", "-p", prefix_for_run, "pip", "install"] + shlex.split(reqs),
                        popen=True, stream_tag="pip_install")
                perf["pip_install_s"] = time.perf_counter() - t
                logs.append(getattr(r, "stdout", ""))
                if r.returncode != 0:
                    for c in umount_cmds: run(c, log=False)
                    _emit("error", "[pip_install] failed")
                    return _finalize_and_return({"ok": False, "stderr": f"[pip_install] {r.stderr}", "stdout": "".join(logs),
                            "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"})
                else:
                    did_install = True
                pip_used = True
            else:
                did_install = True

    # === Capture --explicit juste après installation (base pour Option A/B)
    ok_exp_b, explicit_b, _ = list_explicit_for_prefix(prefix_for_run)
    if ok_exp_b:
        explicit_before_text = sanitize_explicit(explicit_b)

    # Option A: préparer un prefix propre AVANT exécution (jamais exécuté)
    if explicit_before_text and PACK_BEFORE_RUN and _wants_heavy_pack(publish_mode):
        clean_pre_prefix = os.path.join(tmp_root, f"prepack-{int(time.time()*1000)}")
        _emit("reproduce", f"prepack reproduce -> {clean_pre_prefix}", kind="phase")
        okc, _, err = create_from_explicit_text(clean_pre_prefix, explicit_before_text)
        if not okc:
            logs.append(f"[PREPACK] reproduce failed: {err}\n")
            clean_pre_prefix = None
        else:
            logs.append(f"[PREPACK] ready: {clean_pre_prefix}\n")

    if did_install:  # <<< ADDED (conservé)
        publish_after_run = True
        msg = f"[DEBUG] Forcing publish_after_run=True because deps were installed into {prefix_for_run}"
        logs.append(msg)
        #_emit("debug", msg, kind="log")

    dep_names_for_ver = dep_names or []
    installed_versions = {}
    if dep_names_for_ver:
        installed_versions = get_installed_versions(
            prefix_for_run,
            dep_names_for_ver,
            python_exe if is_sqsh_fastpath else None
        )
    installed_versions = {k: v for k, v in (installed_versions or {}).items() if v}
    golden_exact_name = _golden_exact_name_from_versions(pyver, installed_versions) if installed_versions else golden_base

    # NEW: si l'utilisateur n'a pas fourni toutes les versions (reqs partiels),
    # et qu'on a pu déduire des versions installées, vérifier si une golden existe déjà.
    # Si elle existe (sqsh/arch/sidecar), on skip la publication pour ne pas dupliquer.
    try:
        missing_versions = bool(dep_names) and (len(exact_asked) != len(dep_names))
    except Exception:
        missing_versions = False
    if installed_versions and missing_versions:
        try:
            already_exists = any(os.path.exists(p) for p in (
                _sqsh_path(golden_root, golden_exact_name),
                _arch_path(golden_root, golden_exact_name),
                _sidecar_explicit(golden_root, golden_exact_name),
            ))
        except Exception:
            already_exists = False
        if already_exists:
            publish_after_run = False
            _emit("publish", f"skip: golden already exists ({golden_exact_name})", kind="event",
                  data={"name": golden_exact_name})

    env_vars = {
        "PYTHONDONTWRITEBYTECODE": "1",
        "XDG_CACHE_HOME": os.path.join(tmp_root, f"cache-{rid}"),
        "MPLCONFIGDIR": os.path.join(tmp_root, f"mpl-{rid}"),
        "PIP_CACHE_DIR": os.path.join(tmp_root, f"pip-{rid}"),
        "NUMBA_CACHE_DIR": os.path.join(tmp_root, f"numba-{rid}"),
        "TRANSFORMERS_CACHE": os.path.join(tmp_root, f"hf-{rid}"),
        # Evite que pip vise /home/ray/.cache/pip → plus de warning
        "HOME": os.path.join(tmp_root, f"home-{rid}"),
    }
    for k,v in env_vars.items():
        # Crée les dossiers uniquement pour les valeurs qui ressemblent à des chemins
        try:
            if os.sep in str(v):
                pathlib.Path(v).mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    # ====== RUN: code inline OU bundle (script) OU bundle (fonction) ======
    result_stdout = ""
    result_stderr = ""
    result_returncode = 0
    function_return = None

    if bundle_bytes and (bundle_type or "zip") == "zip":
        _emit("bundle", "received zip bundle", kind="event")
        bundle_dir = pathlib.Path(tmp_root) / f"bundle-{int(time.time()*1000)}"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        bundle_dir_path = str(bundle_dir)
        try:
            with zipfile.ZipFile(io.BytesIO(bundle_bytes), "r") as zf:
                zf.extractall(bundle_dir)
        except Exception as e:
            _emit("error", f"[bundle] invalid zip: {e}")
            return _finalize_and_return({"ok": False, "stderr": f"[bundle] invalid zip: {e}", "stdout": "".join(logs),
                    "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"})

        ep = entrypoint or "main.py"
        ep_path = bundle_dir / ep
        # Ajoute le bundle au PYTHONPATH pour les imports
        env_vars["PYTHONPATH"] = (str(bundle_dir) + os.pathsep + os.environ.get("PYTHONPATH","")).strip(os.pathsep)

        if call_mode == "func":
            # Appel direct d'une fonction (par défaut main) dans le module déduit ou fourni
            mod = func_module
            if not mod:
                mod = str(pathlib.Path(ep).with_suffix("")).replace(os.sep, ".")
            fn = func_name or "main"
            args_payload = func_args_json if func_args_json is not None else {"args": [], "kwargs": {}}
            if not isinstance(args_payload, str):
                try:
                    args_payload = json.dumps(args_payload, ensure_ascii=False)
                except Exception as e:
                    _emit("error", f"[func_args_json serialize] {e}")
                    return {"ok": False, "stderr": f"[func_args_json serialize] {e}",
                            "stdout": "".join(logs), "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"}
                
            try:
                _emit("debug", f"[FUNC DEBUG] args_payload len={len(args_payload)} head={args_payload[:200]!r}")
                logs.append(f"[FUNC DEBUG] args_payload len={len(args_payload)} head={args_payload[:200]!r}\n")
            except Exception:
                pass

            # NEW: Résoudre les marqueurs de fichiers (tmp/, public/, private/, s3://, skpath:...)
            # AVANT l'appel du shim, pour que pandas lise un chemin local matérialisé.
            try:
                _cfg0 = json.loads(args_payload)
                _rargs, _rkwargs = _resolve_file_args(_cfg0.get("args", []), _cfg0.get("kwargs", {}))
                if (_rargs, _rkwargs) != (_cfg0.get("args", []), _cfg0.get("kwargs", {})):
                    _emit("resolve_args", "file markers resolved", data={"argc": len(_rargs), "kwc": len(_rkwargs)})
                args_payload = json.dumps({"args": _rargs, "kwargs": _rkwargs}, ensure_ascii=False)
            except Exception as e:
                logs.append(f"[FUNC WARN] resolve_file_args skipped: {e}\n")

            shim = (
                "import sys,json,importlib,runpy,os,inspect,base64,hashlib,mimetypes\n"
                "from pathlib import Path\n"
                "\n"
                "# Charge la config (args/kwargs) passée sur argv[1]\n"
                "cfg=json.loads(sys.argv[1]) if len(sys.argv)>1 else {'args':[],'kwargs':{}}\n"
                "args=cfg.get('args',[]); kwargs=cfg.get('kwargs',{})\n"
                "mod=os.environ['FUNCTORY_FUNC_MOD']; fn_name=os.environ.get('FUNCTORY_FUNC_NAME','main')\n"
                "ret=None\n"
                "\n"
                "# --- detection FilePath dans annotations ---\n"
                "def _should_cast_to_fp(ann, fp_cls):\n"
                "  try:\n"
                "    if ann is inspect._empty: return False\n"
                "    if fp_cls is None: return False\n"
                "    if ann is fp_cls: return True\n"
                "    n=getattr(ann,'__name__',None)\n"
                "    if n=='FilePath': return True\n"
                "    s=str(ann)\n"
                "    if 'FilePath' in s: return True\n"
                "    for sub in (getattr(ann,'__args__',()) or ()):   # typing.Optional/Union...\n"
                "      try:\n"
                "        if sub is fp_cls or getattr(sub,'__name__',None)=='FilePath' or 'FilePath' in str(sub):\n"
                "          return True\n"
                "      except Exception:\n"
                "        pass\n"
                "  except Exception:\n"
                "    return False\n"
                "  return False\n"
                "\n"
                "def _apply_fp_cast(fn, fp_cls, a, k):\n"
                "  try:\n"
                "    sig=inspect.signature(fn)\n"
                "    ba=sig.bind_partial(*a, **k)\n"
                "    for name,param in sig.parameters.items():\n"
                "      if name in ba.arguments and _should_cast_to_fp(param.annotation, fp_cls):\n"
                "        v=ba.arguments[name]\n"
                "        if not isinstance(v,(fp_cls,Path)):\n"
                "          try:\n"
                "            ba.arguments[name]=fp_cls(v)\n"
                "          except Exception:\n"
                "            pass\n"
                "    return list(ba.args), dict(ba.kwargs)\n"
                "  except Exception:\n"
                "    return a, k\n"
                "\n"
                "# --- pack retour: si Path/str pointe vers un fichier, on emballe (base64) ---\n"
                "MAX_MB=int(os.environ.get('SK_RETURN_MAX_MB','32000'))\n"
                "MAX_INLINE=MAX_MB*1024*1024\n"
                "\n"
                "def _try_pack_file(v):\n"
                "  p=None\n"
                "  if isinstance(v,Path): p=str(v)\n"
                "  elif isinstance(v,str): p=v\n"
                "  if not p: return None\n"
                "  try:\n"
                "    if os.path.isfile(p):\n"
                "      size=os.path.getsize(p)\n"
                "      name=os.path.basename(p)\n"
                "      if size>MAX_INLINE:\n"
                "        # trop gros: renvoyer un pointeur minimal; le client pourra uploader\n"
                "        with open(p,'rb') as _f:\n"
                "          head=_f.read(1024*1024)\n"
                "        sha_head=hashlib.sha256(head).hexdigest()\n"
                "        return {'_sk_file_ref':{'name':name,'size':size,'source_path':p,'sha256_head':sha_head}}\n"
                "      data=open(p,'rb').read()\n"
                "      sha=hashlib.sha256(data).hexdigest()\n"
                "      ctype=(mimetypes.guess_type(name)[0] or 'application/octet-stream')\n"
                "      return {'_sk_file':{\n"
                "         'name':name,\n"
                "         'size':len(data),\n"
                "         'sha256':sha,\n"
                "         'content_b64':base64.b64encode(data).decode('ascii'),\n"
                "         'source_path':p,\n"
                "         'content_type':ctype\n"
                "      }}\n"
                "  except Exception:\n"
                "    return None\n"
                "  return None\n"
                "\n"
                "def _pack_ret(x):\n"
                "  r=_try_pack_file(x)\n"
                "  if r is not None: return r\n"
                "  if isinstance(x,(list,tuple)):\n"
                "    return [ _pack_ret(v) for v in x ]\n"
                "  if isinstance(x,dict):\n"
                "    # si dict ressemble à {'_type':'FilePath','path':...}\n"
                "    try:\n"
                "      if '_type' in x and 'path' in x and str(x.get('_type')).lower()=='filepath':\n"
                "        r=_try_pack_file(x.get('path'))\n"
                "        if r is not None: return r\n"
                "    except Exception:\n"
                "      pass\n"
                "    # si dict contient déjà _sk_file ou _sk_file_ref, on ne touche pas\n"
                "    if '_sk_file' in x or '_sk_file_ref' in x:\n"
                "      return x\n"
                "    return { k:_pack_ret(v) for k,v in x.items() }\n"
                "  return x\n"
                "\n"
                "# --- Chargement module / fallback runpy si besoin ---\n"
                "def _load_and_call(mod, fn_name, a, k):\n"
                "  try:\n"
                "    m=importlib.import_module(mod)\n"
                "    fn=getattr(m,fn_name,None)\n"
                "    if not callable(fn):\n"
                "      raise AttributeError('function not found in module')\n"
                "    FP=getattr(m,'FilePath',None)\n"
                "    if FP is not None:\n"
                "      a,k=_apply_fp_cast(fn, FP, a, k)\n"
                "    return fn(*a,**k)\n"
                "  except ModuleNotFoundError:\n"
                "    # essaie en tant que chemin .py\n"
                "    path=mod if mod.endswith('.py') else mod+'.py'\n"
                "    if not os.path.exists(path):\n"
                "      raise\n"
                "    ns=runpy.run_path(path, run_name='__main__')\n"
                "    fn=ns.get(fn_name)\n"
                "    if not callable(fn):\n"
                "      raise\n"
                "    FP=ns.get('FilePath')\n"
                "    if FP is not None:\n"
                "      a,k=_apply_fp_cast(fn, FP, a, k)\n"
                "    return fn(*a,**k)\n"
                "  except AttributeError:\n"
                "    # module importé mais fonction absente → tente runpy si fichier existe\n"
                "    path=mod if mod.endswith('.py') else mod+'.py'\n"
                "    if not os.path.exists(path):\n"
                "      raise\n"
                "    ns=runpy.run_path(path, run_name='__main__')\n"
                "    fn=ns.get(fn_name)\n"
                "    if not callable(fn):\n"
                "      raise\n"
                "    FP=ns.get('FilePath')\n"
                "    if FP is not None:\n"
                "      a,k=_apply_fp_cast(fn, FP, a, k)\n"
                "    return fn(*a,**k)\n"
                "\n"
                "try:\n"
                "  ret=_load_and_call(mod, fn_name, args, kwargs)\n"
                "except Exception:\n"
                "  raise\n"
                "\n"
                "# Post-process: emballe les fichiers si le retour référence un fichier local\n"
                "ret=_pack_ret(ret)\n"
                "print(json.dumps({'_sk_func_return':ret}, ensure_ascii=False, default=str), flush=True)\n"
            )
            env_call = {**os.environ, **env_vars,
                        "FUNCTORY_FUNC_MOD": mod,
                        "FUNCTORY_FUNC_NAME": fn}

            _emit("run_code", f"call {mod}:{fn}(...)",
                  kind="phase", data={"entry": ep})
            t = time.perf_counter()
            if is_sqsh_fastpath and python_exe and os.path.isfile(python_exe):
                r = run([python_exe, "-c", shim, args_payload], popen=True, stream_tag="run_code", env=env_call, cwd=str(bundle_dir))
            else:
                r = run([micromamba_bin, "run", "-p", prefix_for_run, "python", "-c", shim, args_payload],
                        popen=True, stream_tag="run_code", env=env_call, cwd=str(bundle_dir))
            perf["run_code_s"] = time.perf_counter() - t
            result_stdout = getattr(r, "stdout", "") or ""
            result_stderr = getattr(r, "stderr", "") or ""
            result_returncode = getattr(r, "returncode", 1)
            #logs.append(result_stdout) retire les sorties ultra longues des bits des fichiers

            # Essaye d’extraire la valeur de retour JSON
            for line in reversed(result_stdout.splitlines()):
                try:
                    obj = json.loads(line.strip())
                    if isinstance(obj, dict) and "_sk_func_return" in obj:
                        function_return = obj["_sk_func_return"]
                        break
                except Exception:
                    continue

        else:
            # Mode historique: exécuter main.py comme script
            if not ep_path.exists():
                _emit("error", f"[bundle] entrypoint not found: {ep}")
                return _finalize_and_return({"ok": False, "stderr": f"[bundle] entrypoint not found: {ep}", "stdout": "".join(logs),
                        "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"})
            _emit("run_code", f"python {ep}", kind="phase")
            t = time.perf_counter()
            if is_sqsh_fastpath and python_exe and os.path.isfile(python_exe):
                r = run([python_exe, str(ep_path)] + (run_args or []),
                        popen=True, stream_tag="run_code", env={**os.environ, **env_vars}, cwd=str(bundle_dir))
            else:
                r = run([micromamba_bin, "run", "-p", prefix_for_run, "python", str(ep_path)] + (run_args or []),
                        popen=True, stream_tag="run_code", env={**os.environ, **env_vars}, cwd=str(bundle_dir))
            perf["run_code_s"] = time.perf_counter() - t
            result_stdout = getattr(r, "stdout", "") or ""
            result_stderr = getattr(r, "stderr", "") or ""
            result_returncode = getattr(r, "returncode", 1)
            #logs.append(result_stdout) retire les sorties ultra longues des bits des fichiers

    else:
        # Fallback: code inline (historique)
        if code is None:
            code = r"""
import sys, numpy as np, pandas as pd
print("EXEC:", sys.executable)
print("PY:", sys.version.split()[0])
print("NUMPY:", np.__version__, "PANDAS:", pd.__version__)
"""
        _emit("run_code", "starting", kind="phase")
        t = time.perf_counter()
        if is_sqsh_fastpath and python_exe and os.path.isfile(python_exe):
            r = run([python_exe, "-c", code], popen=True, stream_tag="run_code", env={**os.environ, **env_vars})
        else:
            r = run([micromamba_bin, "run", "-p", prefix_for_run, "python", "-c", code],
                    popen=True, stream_tag="run_code", env={**os.environ, **env_vars})
        perf["run_code_s"] = time.perf_counter() - t
        result_stdout = getattr(r, "stdout", "") or ""
        result_stderr = getattr(r, "stderr", "") or ""
        result_returncode = getattr(r, "returncode", 1)
        #logs.append(result_stdout) retire les sorties ultra longues des bits des fichiers

    # === Après exécution : capture --explicit pour détecter une dérive et activer Option B si besoin
    ok_exp_a, explicit_a, _ = list_explicit_for_prefix(prefix_for_run)
    explicit_after_text = sanitize_explicit(explicit_a) if ok_exp_a else None  # s'aligne sur helper global
    # NB: on utilise la version locale sanitize_explicit pour la logique interne
    if ok_exp_a and not explicit_after_text:
        try:
            explicit_after_text = sanitize_explicit(explicit_a)
        except Exception:
            explicit_after_text = None
    env_changed = False
    if explicit_before_text and explicit_after_text:
        env_changed = (explicit_before_text != explicit_after_text)

    if result_returncode != 0:
        for c in umount_cmds: run(c, log=False)
        _emit("error", "[run] failed")
        return _finalize_and_return({"ok": False, "stderr": f"[run] {result_stderr}", "stdout": "".join(logs),
                "result_stdout": result_stdout, "result_stderr": result_stderr, "result_returncode": result_returncode,
                "timings": perf, "started_at": datetime.utcnow().isoformat()+"Z"})

    # ====== Publication ======
    published = {"explicit": False, "lz4": False, "sqsh": False, "pip_sidecar": False, "meta": False, "name": golden_exact_name}
    publish_errors = []
    if publish_after_run and publish_mode != "none":
        _emit("publish", f"sidecars/meta ({publish_mode})", kind="phase")

        # Choix de la source de publication :
        # - si l'env n'a PAS changé et qu'on a un prefix propre pré-run => publier depuis clean_pre_prefix
        # - si l'env a changé et que REPRODUCE_FOR_PUBLISH_AFTER_RUN => reproduce post-run propre et publier depuis lui
        # - sinon (pas propre dispo) => publier au minimum les sidecars; heavy packs sautés si env changé
        publish_src = prefix_for_run

        if not env_changed and clean_pre_prefix and os.path.isdir(clean_pre_prefix):
            publish_src = clean_pre_prefix
            logs.append(f"[PUBLISH] using clean pre-run prefix: {publish_src}\n")
        elif env_changed and REPRODUCE_FOR_PUBLISH_AFTER_RUN and explicit_after_text:
            clean_post_prefix = os.path.join(tmp_root, f"repack-{int(time.time()*1000)}")
            _emit("reproduce", f"post-run reproduce -> {clean_post_prefix}", kind="phase")
            okc2, _, err2 = create_from_explicit_text(clean_post_prefix, explicit_after_text)
            if okc2:
                publish_src = clean_post_prefix
                logs.append(f"[PUBLISH] env changed → using clean post-run prefix: {publish_src}\n")
            else:
                publish_errors.append(f"reproduce after run failed: {err2}")
                logs.append(f"[PUBLISH] reproduce after run failed, fallback to sidecars-only\n")

        # Sidecar explicit: préférer la version 'after' si dispo, sinon 'before'
        explicit_for_sidecar = explicit_after_text or explicit_before_text
        if explicit_for_sidecar:
            try:
                _atomic_write_text(_sidecar_explicit(golden_root, golden_exact_name), explicit_for_sidecar)
                published["explicit"] = True
            except Exception as e:
                publish_errors.append(f"explicit write: {e}")
        else:
            publish_errors.append("no explicit text available for sidecar")

        # Toujours écrire un pip-requirements piné si possible.
        # - Si l'utilisateur n'a pas précisé les versions, on les déduit de installed_versions
        #   pour les deps demandées (dep_names). Ça garantit un enregistrement "EXACT".
        # - Sinon, on retombe sur la ligne reqs d'origine si pip a été utilisé.
        try:
            pip_line = None
            if dep_names and installed_versions:
                pins = [f"{n}=={installed_versions.get(n)}"
                        for n in dep_names if installed_versions.get(n)]
                if pins:
                    pip_line = " ".join(pins)
            if not pip_line and pip_used and (reqs or "").strip():
                # fallback: si on a réellement installé via pip et que l'utilisateur a fourni une ligne
                pip_line = (reqs or "").strip()
            if pip_line:
                _atomic_write_text(_sidecar_pip(golden_root, golden_exact_name), pip_line + "\n")
                published["pip_sidecar"] = True
        except Exception as e:
            publish_errors.append(f"pip sidecar: {e}")

        try:
            _atomic_write_json(_sidecar_meta(golden_root, golden_exact_name), {
                "python": pyver,
                "deps": installed_versions,
                "source": ("conda" if not pip_used else "conda+pip"),
                "published_at": datetime.utcnow().isoformat()+"Z",
                "env_changed_after_run": env_changed,
            })
            published["meta"] = True
        except Exception as e:
            publish_errors.append(f"meta: {e}")

        # Heavy packs: si env a changé et qu'on n'a pas de prefix propre, on les saute.
        can_heavy_pack = _wants_heavy_pack(publish_mode) and (not env_changed or (env_changed and (publish_src != prefix_for_run)))

        if publish_mode in ("explicit+lz4", "all") and can_heavy_pack:
            ok_lz4, msg = pack_clone_to_nas_lz4(publish_src, golden_exact_name, _arch_path(golden_root, golden_exact_name))
            if ok_lz4: published["lz4"] = True
            else: publish_errors.append(msg)

        if publish_mode in ("explicit+sqsh", "all") and can_heavy_pack:
            if not which("mksquashfs"):
                publish_errors.append("mksquashfs missing (install squashfs-tools)")
            else:
                ok_sq, msg = pack_clone_to_sqsh(publish_src, golden_exact_name, _sqsh_path(golden_root, golden_exact_name))
                if ok_sq: published["sqsh"] = True
                else: publish_errors.append(msg)

    for c in umount_cmds: run(c, log=False)
    if cleanup and os.path.isdir(clone_prefix) and (not mounted):
        _ = subprocess.run([micromamba_bin, "env", "remove", "-y", "-p", clone_prefix], capture_output=True, text=True)
    # Nettoyage des prefixes propres temporaires
    if cleanup:
        try:
            if clean_pre_prefix and os.path.isdir(clean_pre_prefix):
                _ = subprocess.run([micromamba_bin, "env", "remove", "-y", "-p", clean_pre_prefix], capture_output=True, text=True)
        except Exception:
            pass
        try:
            if clean_post_prefix and os.path.isdir(clean_post_prefix):
                _ = subprocess.run([micromamba_bin, "env", "remove", "-y", "-p", clean_post_prefix], capture_output=True, text=True)
        except Exception:
            pass

    perf["total_in_worker_s"] = time.perf_counter() - t0
    _emit("done", "success")

    

    return _finalize_and_return({
        "ok": True,
        "host": __import__("socket").gethostname(),
        "chosen": chosen[0] if chosen else "CREATE/EXPLICIT",
        "prefix_used": prefix_for_run,
        "published": published,
        "publish_errors": publish_errors,
        "golden_exact_name": golden_exact_name,
        "installed_versions": installed_versions,
        "timings": perf,
        "stdout": "".join(logs),
        "stderr": "",
        "result_stdout": result_stdout,
        "result_stderr": result_stderr,
        "result_returncode": result_returncode,
        "function_return": function_return,
        "started_at": datetime.utcnow().isoformat()+"Z",
    })


# ============== Objet simple d'utilisation ==============
class FunctoryRayClient:
    """
    Soumission de code, bundles (dossier/.zip), streaming temps réel, publication optionnelle.
    + Mode 'only_main' pour exécuter uniquement la fonction main() du fichier ou du main.py d'un bundle.
    + Appel direct d'une fonction (ex: pkg.mod:main) avec args/kwargs.
    + NEW: prise en charge d'arguments 'kind' côté worker (path/s3) pour résoudre des fichiers externes.
    """
    def __init__(self,
                 ray_addr: str = RAY_ADDR,
                 micromamba_bin: str = MICROMAMBA_BIN,
                 golden_root: str = GOLDEN_ROOT,
                 env_root: str = ENV_ROOT,
                 tmp_root: str = TMP_ROOT,
                 default_pyver: str = PYVER,
                 default_reqs: str = REQS,
                 publish_after_run: bool = PUBLISH_AFTER_RUN,
                 publish_mode: str = PUBLISH_MODE,
                 cleanup: bool = CLEANUP,
                 auto_init_ray: bool = True):
        self.ray_addr = ray_addr
        self.micromamba_bin = micromamba_bin
        self.golden_root = golden_root
        self.env_root = env_root
        self.tmp_root = tmp_root
        self.default_pyver = default_pyver
        self.default_reqs = default_reqs
        self.publish_after_run = publish_after_run
        self.publish_mode = publish_mode
        self.cleanup = cleanup
        self._jobs: dict[str, "ray.ObjectRef"] = {}
        self.embed_resolver = bool(EMBED_RESOLVER)
        self._maybe_start_embedded_resolver()
        if auto_init_ray:
            self._ensure_ray()
    
    def _maybe_start_embedded_resolver(self):
        """
        Démarre un /resolve intégré si EMBED_RESOLVER=True ET que SK_SHIM_RESOLVER n'est pas déjà défini.
        Les URL présignées sont générées avec boto3 côté client; les workers n'ont pas les creds.
        Propage ensuite SK_SHIM_RESOLVER/SK_SHIM_API_KEY dans l'env du process pour _ensure_ray().
        """
        if not self.embed_resolver:
            return
        if os.environ.get("SK_SHIM_RESOLVER"):
            # Déjà fourni (sidecar externe) → ne rien faire
            return

        # Import locaux pour ne pas imposer boto3 aux workers
        import json, threading, socket
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from urllib.parse import urlparse, parse_qs
        try:
            import boto3
            from botocore.client import Config
        except Exception as e:
            print(f"[EMBED_RESOLVER] boto3 manquant ({e}) → désactivé. "
                f"Installe boto3 ou renseigne SK_SHIM_RESOLVER.", flush=True)
            return

        # Prépare client S3/MinIO
        endpoint = os.environ.get("AWS_ENDPOINT_URL_S3") or os.environ.get("AWS_ENDPOINT_URL")
        region   = os.environ.get("AWS_REGION", "us-east-1")
        force_path = str(os.environ.get("AWS_S3_FORCE_PATH_STYLE", "true")).lower() == "true"

        s3 = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY"),
            config=Config(signature_version="s3v4",
                        s3={"addressing_style": "path" if force_path else "auto"})
        )

        # Mappings logiques
        try:
            mappings = json.loads(MAPPINGS_JSON_ENV or "{}")
        except Exception:
            mappings = {}
        default_bucket = DEFAULT_BUCKET_ENV

        api_key = RESOLVER_API_KEY.strip()

        def _parse_path(p: str):
            p = (p or "").strip()
            if not p:
                raise ValueError("empty path")
            if p.startswith("s3://"):
                u = urlparse(p)
                return u.netloc, u.path.lstrip("/")
            top, _, rest = p.partition("/")
            m = mappings.get(top)
            if not m:
                if not default_bucket:
                    raise ValueError(f"unknown logical root '{top}' and no DEFAULT_BUCKET")
                return default_bucket, p
            bucket = m["bucket"]
            prefix = (m.get("prefix") or "").lstrip("/")
            key = "/".join([seg for seg in (prefix, rest) if seg]).lstrip("/")
            return bucket, key

        class Handler(BaseHTTPRequestHandler):
            def _auth(self):
                if not api_key:
                    return True
                h = self.headers.get("X-API-Key") or ""
                ba = self.headers.get("Authorization") or ""
                if h.strip() == api_key:
                    return True
                if ba.lower().startswith("bearer ") and ba.split(" ",1)[1].strip() == api_key:
                    return True
                return False

            def do_GET(self):
                try:
                    p = urlparse(self.path)
                    if p.path == "/healthz":
                        self.send_response(200); self.end_headers()
                        self.wfile.write(b'{"ok": true}')
                        return
                    if p.path != "/resolve":
                        self.send_response(404); self.end_headers()
                        self.wfile.write(b'{"error":"not found"}'); return
                    if not self._auth():
                        self.send_response(401); self.end_headers()
                        self.wfile.write(b'{"error":"bad api key"}'); return
                    qs = parse_qs(p.query or "")
                    logical = (qs.get("path") or [""])[0]
                    if not logical:
                        self.send_response(400); self.end_headers()
                        self.wfile.write(b'{"error":"path param required"}'); return
                    try:
                        bucket, key = _parse_path(logical)
                    except Exception as e:
                        self.send_response(400); self.end_headers()
                        self.wfile.write(f'{{"error":"bad path: {e}"}}'.encode()); return
                    try:
                        url = s3.generate_presigned_url(
                            ClientMethod="get_object",
                            Params={"Bucket": bucket, "Key": key},
                            ExpiresIn=RESOLVER_TTL
                        )
                    except Exception as e:
                        self.send_response(404); self.end_headers()
                        self.wfile.write(f'{{"error":"cannot presign: {e}"}}'.encode()); return
                    body = json.dumps({"url": url, "bucket": bucket, "key": key, "expires_in": RESOLVER_TTL}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except Exception as e:
                    try:
                        self.send_response(500); self.end_headers()
                        self.wfile.write(f'{{"error":"{e}"}}'.encode())
                    except Exception:
                        pass

            # Pas de logs verbeux
            def log_message(self, fmt, *args):  # noqa
                return

        # Bind : si le port demandé est pris, on retombe sur port 0 (auto)
        try:
            httpd = HTTPServer((RESOLVER_BIND, RESOLVER_PORT), Handler)
        except OSError:
            httpd = HTTPServer((RESOLVER_BIND, 0), Handler)

        actual_port = httpd.server_address[1]

        # IP publiée (joignable par workers)
        def _guess_ip():
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                ip = s.getsockname()[0]
                s.close()
                return ip
            except Exception:
                return socket.gethostbyname(socket.gethostname())

        public_host = (RESOLVER_PUBLIC_HOST or _guess_ip()).strip()
        resolver_url = f"http://{public_host}:{actual_port}/resolve"

        t = threading.Thread(target=httpd.serve_forever, name="functory-embedded-resolver", daemon=True)
        t.start()

        # Expose aux workers via _ensure_ray()
        os.environ["SK_SHIM_RESOLVER"] = resolver_url
        if api_key:
            os.environ["SK_SHIM_API_KEY"] = api_key

        # Info debug
        print(f"[EMBED_RESOLVER] listening on {RESOLVER_BIND}:{actual_port} "
            f"(published as {resolver_url})", flush=True)

    #"""

    def _ensure_ray(self):
        import pathlib, os, ray

        # Fichier courant = .../client_ray/client/functory_ray_client.py
        here = pathlib.Path(__file__).resolve()
        pkg_root = here.parents[1]        # .../client_ray
        project_root = pkg_root.parent    # racine qui contient 'client_ray'

        env_vars = {
            "PYTHONPATH": str(project_root),
            # Résolveur côté sidecar (optionnels : vides si non définis côté lanceur)
            "SK_SHIM_RESOLVER": os.environ.get("SK_SHIM_RESOLVER", ""),
            "SK_SHIM_API_KEY":  os.environ.get("SK_SHIM_API_KEY",  ""),
            "SK_MAX_DOWNLOAD_BYTES": os.environ.get("SK_MAX_DOWNLOAD_BYTES", ""),
            "SK_MATERIAL_ROOT": os.environ.get("SK_MATERIAL_ROOT", ""),
            "SK_RETURN_MAX_MB": os.environ.get("SK_RETURN_MAX_MB", "32000"),
            "SK_LOGS_MAX_CHARS": os.environ.get("SK_LOGS_MAX_CHARS", "200000"),
            "SK_RESULT_MAX_CHARS": os.environ.get("SK_RESULT_MAX_CHARS", "200000"),
        }

        ray.init(
            self.ray_addr,
            ignore_reinit_error=True,
            log_to_driver=True,
            runtime_env={
                "working_dir": str(project_root),
                "env_vars": env_vars,
            },
        )

    """
    
    def _ensure_ray(self):
        import pathlib, os, ray

        # Fichier courant = .../client_ray/client/functory_ray_client.py
        here = pathlib.Path(__file__).resolve()
        pkg_root = here.parents[1]        # .../client_ray
        project_root = pkg_root.parent    # racine qui contient 'client_ray'
        workdir = str(pathlib.Path(__file__).parent.resolve())

        env_vars = {
            "PYTHONPATH": workdir,
            # Résolveur côté sidecar (optionnels : vides si non définis côté lanceur)
            "SK_SHIM_RESOLVER": os.environ.get("SK_SHIM_RESOLVER", ""),
            "SK_SHIM_API_KEY":  os.environ.get("SK_SHIM_API_KEY",  ""),
            "SK_MAX_DOWNLOAD_BYTES": os.environ.get("SK_MAX_DOWNLOAD_BYTES", ""),
            "SK_MATERIAL_ROOT": os.environ.get("SK_MATERIAL_ROOT", ""),
        }

        ray.init(
            self.ray_addr,
            ignore_reinit_error=True,
            log_to_driver=True,
            runtime_env={
                "working_dir": workdir,
                "env_vars": env_vars,
            },
        )

    """

    def _ensure(self) -> None:
        """Garantit qu'on est connecté à Ray."""
        try:
            import ray  # shadow import safety
            if not ray.is_initialized():
                self._ensure_ray()
        except Exception:
            # Si init échoue ici, on relancera l’exception à l’appel suivant
            self._ensure_ray()

    # ---------- Cluster / Worker metrics (NEW) ----------
    def _list_nodes_state(self):
        """
        Retourne une liste de noeuds avec ressources totales/disponibles quand possible.
        On tente d'abord ray.util.state (Ray 2.x), sinon fallback sur ray.nodes() (totaux uniquement).
        Schéma de sortie par noeud:
          {
            'node_id': str, 'ip': str, 'hostname': str,
            'alive': bool, 'is_head': bool,
            'resources_total': dict, 'resources_available': dict|None
          }
        """
        self._ensure_ray()
        nodes_out = []

        # 1) Chemin "idéal": ray.util.state (per-node available/total)
        try:
            from ray.util import state as ray_state  # Ray 2.x
            try:
                nodes = ray_state.list_nodes()  # renvoie des objets NodeDetails (ou dict-like)
            except TypeError:
                # Certaines versions exigent un flag; on re-essaie sans options
                nodes = ray_state.list_nodes()
            for n in nodes:
                # Supporte objets dataclass et dict
                if hasattr(n, "as_dict"):
                    d = n.as_dict()
                elif hasattr(n, "to_dict"):
                    d = n.to_dict()
                elif isinstance(n, dict):
                    d = n
                else:
                    d = getattr(n, "__dict__", {}) or {}

                # Champs robustes selon versions
                alive = bool(d.get("alive", d.get("Alive", True)))
                node_type = (d.get("node_type") or d.get("NodeType") or "").lower()
                is_head = (node_type == "head")

                nodes_out.append({
                    "node_id": d.get("node_id") or d.get("NodeID"),
                    "ip": d.get("node_ip") or d.get("NodeManagerAddress"),
                    "hostname": d.get("node_name") or d.get("NodeManagerHostname"),
                    "alive": alive,
                    "is_head": is_head,
                    "resources_total": d.get("resources_total") or d.get("ResourcesTotal") or d.get("resources") or d.get("Resources") or {},
                    "resources_available": d.get("resources_available") or d.get("ResourcesAvailable") or {},
                })
        except Exception:
            nodes_out = []

        # 2) Fallback: ray.nodes() (pas de "available" par noeud)
        if not nodes_out:
            try:
                for n in ray.nodes():
                    nodes_out.append({
                        "node_id": n.get("NodeID"),
                        "ip": n.get("NodeManagerAddress"),
                        "hostname": n.get("NodeManagerHostname"),
                        "alive": n.get("Alive", False),
                        "is_head": False,  # inconnu ici; heuristique ci-dessous
                        "resources_total": n.get("Resources", {}) or {},
                        "resources_available": None,  # indisponible dans ce mode
                    })
            except Exception:
                pass

        # Heuristique pour marquer le head si aucune info explicite:
        if nodes_out and not any(nd.get("is_head") for nd in nodes_out):
            alive_nodes = [nd for nd in nodes_out if nd.get("alive")]
            # s'il existe un noeud avec CPU==0 → plausible head
            zeros = [nd for nd in alive_nodes if float((nd.get("resources_total") or {}).get("CPU", 0) or 0) == 0.0]
            if zeros:
                zeros[0]["is_head"] = True
            elif alive_nodes:
                # à défaut, on marque le 1er vivant comme head
                alive_nodes[0]["is_head"] = True

        return nodes_out

    def _cluster_resource_totals(self, resource_name="CPU"):
        """
        Agrégats cluster (tous noeuds): total/available pour une resource (CPU/GPU).
        Utilise les APIs cluster-level de Ray (fiables même sans per-node available).
        """
        self._ensure_ray()
        try: cr = ray.cluster_resources() or {}
        except Exception: cr = {}
        try: ar = ray.available_resources() or {}
        except Exception: ar = {}
        total = float(cr.get(resource_name, 0.0) or 0.0)
        avail = float(ar.get(resource_name, 0.0) or 0.0)
        used = max(total - avail, 0.0)
        return {"total": total, "available": avail, "used": used}

    def current_worker_snapshot(self):
        """
        Vue détaillée par worker (noeud) côté cluster (hors head si détectable).
        Retourne:
          {
            'timestamp': iso,
            'workers_total': int,
            'workers_busy': int,
            'workers_idle': int,
            'cpu': {'total': float, 'used': float, 'free': float},
            'gpu': {'total': float, 'used': float, 'free': float},
            'by_node': [
                {'node_id', 'hostname', 'ip', 'cpu_total', 'cpu_free', 'gpu_total', 'gpu_free', 'busy', 'alive'}
            ]
          }
        """
        from datetime import datetime
        nodes = self._list_nodes_state()
        workers = [n for n in nodes if n.get("alive") and not n.get("is_head")]

        by_node = []
        cpu_total = cpu_free = 0.0
        gpu_total = gpu_free = 0.0
        busy_count = idle_count = 0

        for n in workers:
            rtot = n.get("resources_total") or {}
            rav  = n.get("resources_available")  # peut être None en fallback

            ct = float(rtot.get("CPU", 0.0) or 0.0)
            gt = float(rtot.get("GPU", 0.0) or 0.0)

            if isinstance(rav, dict):
                cf = float(rav.get("CPU", 0.0) or 0.0)
                gf = float(rav.get("GPU", 0.0) or 0.0)
                is_busy = (ct - cf) > 1e-6 or (gt - gf) > 1e-6
            else:
                # Pas d'info per-node disponible: on ne sait pas dire par noeud → on suppose "unknown"
                # On considérera l'occupation via agrégats cluster plus bas.
                cf = None
                gf = None
                is_busy = None  # inconnu

            by_node.append({
                "node_id": n.get("node_id"),
                "hostname": n.get("hostname"),
                "ip": n.get("ip"),
                "cpu_total": ct,
                "cpu_free": cf,
                "gpu_total": gt,
                "gpu_free": gf,
                "busy": is_busy,
                "alive": True,
            })

            cpu_total += ct
            gpu_total += gt
            if cf is not None:
                cpu_free += cf
            if gf is not None:
                gpu_free += gf
            if is_busy is True:
                busy_count += 1
            elif is_busy is False:
                idle_count += 1

        # Si on n'a pas su calculer busy/idle par noeud (fallback), on approx via CPU cluster
        if busy_count == 0 and idle_count == 0 and workers:
            # Approx: on estime le nombre de workers occupés en fonction de l'utilisation CPU moyenne
            cluster_cpu = self._cluster_resource_totals("CPU")
            used = cluster_cpu["used"]
            # moyenne CPU par worker (évite div/0)
            avg = max(cpu_total / len(workers), 1e-9)
            approx_busy = int(min(len(workers), round(used / avg)))
            busy_count = approx_busy
            idle_count = max(len(workers) - approx_busy, 0)

        # Free/used au niveau workers (si per-node free absent, on bascule sur agrégats cluster)
        if cpu_free == 0.0 and any(nd["cpu_free"] is None for nd in by_node):
            csum = self._cluster_resource_totals("CPU")
            cpu_free = csum["available"]
        cpu_used = max(cpu_total - cpu_free, 0.0)

        if gpu_free == 0.0 and any(nd["gpu_free"] is None for nd in by_node):
            gsum = self._cluster_resource_totals("GPU")
            gpu_free = gsum["available"]
        gpu_used = max(gpu_total - gpu_free, 0.0)

        return {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "workers_total": len(workers),
            "workers_busy": busy_count,
            "workers_idle": idle_count,
            "cpu": {"total": cpu_total, "used": cpu_used, "free": cpu_free},
            "gpu": {"total": gpu_used + gpu_free, "used": gpu_used, "free": gpu_free},
            "by_node": by_node,
        }

    def get_worker_counts(self):
        """
        Résumé minimal demandé: combien de workers totaux, pris (busy) et disponibles (idle).
        """
        snap = self.current_worker_snapshot()
        return {
            "workers_total": snap["workers_total"],
            "workers_busy": snap["workers_busy"],
            "workers_available": snap["workers_idle"],
        }
    
    def _minio_client(self):
        try:
            import boto3
            from botocore.client import Config
        except Exception as e:
            raise RuntimeError(f"boto3 requis côté client pour upload MinIO: {e}")
        endpoint = os.environ.get("AWS_ENDPOINT_URL_S3") or os.environ.get("AWS_ENDPOINT_URL")
        region   = os.environ.get("AWS_REGION", "us-east-1")
        force_path = str(os.environ.get("AWS_S3_FORCE_PATH_STYLE", "true")).lower() == "true"
        return boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY"),
            config=Config(signature_version="s3v4",
                          s3={"addressing_style": "path" if force_path else "auto"})
        )

    def _choose_bucket_key(self, filename: str, *, content_bytes: bytes = b"", sha256: str | None = None):
        import json, os, datetime, hashlib, uuid

        # --- 1) Choix du bucket ---
        target = (os.environ.get("SK_OUTPUT_TARGET_BUCKET") or "").strip()  # "tmp" | "public" | "private" | "mon-bucket"
        bucket = ""
        class_root = None  # "tmp/public/private" => pas de préfixe "tmp/" dans la key

        if target:
            if target in ("tmp", "public", "private"):
                class_root = target
                try:
                    mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
                except Exception:
                    mappings = {}
                # si mapping défini, on l'utilise, sinon le bucket = target (ex: "tmp")
                bucket = (mappings.get(target, {}) or {}).get("bucket") or target
            else:
                # bucket explicite fourni par l'utilisateur
                bucket = target

        # ⚠️ Forcer 'tmp' si rien n'a été explicitement demandé
        if not bucket:
            bucket = "tmp"
            class_root = "tmp"

        # Si le bucket est l'un des racines logiques, s'assurer que class_root est posé
        if bucket in ("tmp", "public", "private") and class_root is None:
            class_root = bucket

        # --- 2) Eléments pour la key ---
        now = datetime.datetime.utcnow()
        year = now.strftime("%Y")
        month = now.strftime("%m")
        tenant = (os.environ.get("SK_TENANT_ID") or "unknown-tenant").strip()
        user   = (os.environ.get("SK_USER_ID")   or "unknown-user").strip()

        if content_bytes:
            hash_hex = hashlib.md5(content_bytes).hexdigest()
        elif sha256:
            hash_hex = sha256[:32]
        else:
            hash_hex = uuid.uuid4().hex

        fname = filename or "file.bin"
        safe  = "".join(c if c.isalnum() or c in "._- " else "_" for c in fname)

        # --- 3) Construction de la key ---
        if class_root in ("tmp", "public", "private"):
            # PAS de "tmp/" en tête
            key = f"{tenant}/function_upload/{year}/{month}/{user}/{hash_hex}/{safe}"
        else:
            # Compat: si on n'est pas sur une racine logique, on garde l'ancien préfixe "tmp/"
            key = f"tmp/{tenant}/function_upload/{year}/{month}/{user}/{hash_hex}/{safe}"

        return bucket, key

    def _upload_files_in_return(self, obj):
        """Traverse obj; upload tout {'_sk_file': {...}} à MinIO; remplace par descripteur S3."""
        import base64, json
        s3 = None
        uploaded = []

        def up_one(skf: dict):
            nonlocal s3
            if s3 is None:
                s3 = self._minio_client()
            name = skf.get("name") or "file.bin"
            data_b64 = skf.get("content_b64") or ""
            raw = base64.b64decode(data_b64.encode("ascii")) if data_b64 else b""
            size = len(raw)
            sha  = skf.get("sha256")
            ctype = skf.get("content_type") or "application/octet-stream"
            bucket, key = self._choose_bucket_key(name, content_bytes=raw, sha256=sha)
            s3.put_object(Bucket=bucket, Key=key, Body=raw, ContentType=ctype)
            try:
                url = s3.generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=3600)
            except Exception:
                url = None
            desc = {
                "_type": "s3file",
                "bucket": bucket,
                "key": key,
                "url": f"s3://{bucket}/{key}",
                "presigned_url": url,
                "size": size,
                "sha256": sha,
                "name": name,
            }
            uploaded.append(desc)
            return desc

        def walk(x):
            if isinstance(x, dict):
                if "_sk_file" in x and isinstance(x["_sk_file"], dict):
                    return up_one(x["_sk_file"])
                # Si retour trop gros → _sk_file_ref (on laisse tel quel)
                if "_sk_file_ref" in x:
                    return x
                return {k: walk(v) for k, v in x.items()}
            if isinstance(x, (list, tuple)):
                return [walk(v) for v in x]
            return x

        new_obj = walk(obj)
        return new_obj, uploaded

    def submit(self, code: str = None,
            pyver: str | None = None,
            reqs: str | None = None,
            stream: bool = False,
            on_event=None,
            publish_mode: str | None = None,
            force_publish: bool = False,
            bundle_path: str | None = None,
            entrypoint: str | None = None,
            run_args: list | None = None,
            # --- appel de fonction explicite ---
            function: str | None = None,     # "pkg.mod:func" ; si None => mode script
            func_args: list | None = None,
            func_kwargs: dict | None = None,
            # --- mode simple pour juste exécuter main() ---
            only_main: bool = False,
            main_args: list | None = None,
            main_kwargs: dict | None = None,
            detach: bool = False,
            ) -> dict:
        """
        Modes:
        - Code inline:     code="..."
        - Bundle script:   bundle_path=..., entrypoint="main.py", run_args=[...]
        - Bundle fonction: function="pkg.mod:func" (ex: "main"), avec args/kwargs
        - ONLY MAIN mode : only_main=True (sur fichier .py, dossier, ou .zip) + main_args/main_kwargs

        Streaming: stream=True, on_event=callable
        Publication: publish_mode/force_publish overrides
        """
        # Queue d'événements
        progress_q = None
        if stream:
            try:
                from ray.util.queue import Queue
                progress_q = Queue(maxsize=1000)
                # 👇 Warm-up pour Ray Client: matérialise l’acteur avant sérialisation
                try:
                    _ = progress_q.qsize()   # RPC légère => attend que l’acteur soit prêt
                except Exception:
                    pass
            except Exception:
                progress_q = None

        self._ensure_ray()

        effective_publish_after = (self.publish_after_run or bool(force_publish))
        effective_publish_mode  = (publish_mode or self.publish_mode)

        # Bundle en mémoire si demandé (fichier .py, dossier, .zip => toujours zip en mémoire)
        bundle_bytes = None
        bundle_type  = None
        call_mode = None
        func_module = None
        func_name   = None
        func_args_json = None

        if bundle_path:
            bundle_bytes = _zip_dir_to_bytes(bundle_path)
            bundle_type  = "zip"
            if entrypoint is None:
                # pour dossier ou fichier isolé, par défaut main.py (ou le nom du fichier .py)
                p = pathlib.Path(bundle_path)
                entrypoint = p.name if (p.is_file() and p.suffix == ".py") else "main.py"

        # Si l'utilisateur a spécifié only_main, on force l'appel de main()
        if only_main:
            function = function or "main"
            main_args = main_args or []
            main_kwargs = main_kwargs or {}

        # Parse function spec si fourni (que ce soit via only_main ou explicitement)
        if function:
            call_mode = "func"
            if ":" in function:
                func_module, func_name = function.split(":", 1)
            else:
                func_module, func_name = None, function  # module déduit côté worker (depuis entrypoint)

            # Normalise les inputs
            main_args  = main_args  or []
            main_kwargs = main_kwargs or {}
            have_func_args   = (func_args is not None and len(func_args) > 0)
            have_func_kwargs = (func_kwargs is not None and len(func_kwargs) > 0)

            final_args = func_args if have_func_args else (main_args or [])

            if have_func_kwargs:
                final_kwargs = dict(main_kwargs)
                final_kwargs.update(func_kwargs)
            else:
                final_kwargs = dict(main_kwargs)

            func_args_json = json.dumps({"args": final_args, "kwargs": final_kwargs}, ensure_ascii=False)

            # --- DEBUG client : on logge ce qu'on envoie réellement au worker
            try:
                _dbg_preview = (func_args_json[:200] + ("…" if len(func_args_json) > 200 else ""))
                print(f"[CLIENT DEBUG] function={function} only_main={only_main} "
                    f"final_args={final_args!r} final_kwargs={final_kwargs!r} json={_dbg_preview}")
            except Exception:
                pass

        job = _run_in_mamba.remote(
            pyver = pyver or self.default_pyver,
            reqs  = reqs  or "",
            micromamba_bin = self.micromamba_bin,
            golden_root = self.golden_root,
            env_root = self.env_root,
            tmp_root = self.tmp_root,
            cleanup = self.cleanup,
            code = code,
            publish_after_run = effective_publish_after,
            publish_mode = effective_publish_mode,
            progress_queue = progress_q,
            bundle_bytes = bundle_bytes,
            bundle_type = bundle_type,
            entrypoint = entrypoint,
            run_args = run_args or [],
            call_mode = call_mode,
            func_module = func_module,
            func_name = func_name,
            func_args_json = func_args_json,
        )

        try:
            job_id = job.hex()
            self._jobs[job_id] = job
        except Exception:
            job_id = None

        def _drain_events(block=False):
            if not stream or progress_q is None:
                return False
            cb = on_event or (lambda e: print(f"[{e.get('stage')}] {e.get('msg','')}".rstrip()))
            got_any = False
            while True:
                try:
                    evt = progress_q.get(block=block, timeout=0.1)
                    got_any = True
                    cb(evt)
                except Exception:
                    break
            return got_any

        if detach:
            # Return immediately with a handle you can cancel/wait later
            return {
                "ok": None,
                "result": "",
                "logs": "",
                "error": "",
                "meta": {
                    "job_id": job_id,
                    "started_at": datetime.utcnow().isoformat()+"Z",
                },
                "raw": None,
            }

        if stream and progress_q is not None:
            # Évite ray.wait() en mode client → thread qui fait ray.get()
            res_box: dict = {}
            err_box: dict = {}

            def _waiter():
                try:
                    res_box["r"] = ray.get(job)
                except Exception as e:
                    err_box["e"] = e

            t = threading.Thread(target=_waiter, daemon=True, name="functory-ray-get")
            t.start()
            # Boucle de drainage des événements pendant que le get() bloque dans le thread
            while t.is_alive():
                _drain_events(block=False)
                time.sleep(0.2)
            _drain_events(block=True)
            if "e" in err_box:
                raise err_box["e"]
            res = res_box.get("r")
        else:
            res = ray.get(job)

        # ===================== NEW: upload auto des fichiers retournés =====================
        # ===================== NEW: upload auto des fichiers retournés =====================
        uploaded_files = []
        try:
            fr = res.get("function_return", None)
            if fr is not None:
                fr2, uploaded = self._upload_files_in_return(fr)
                res["function_return"] = fr2
                uploaded_files = uploaded or []
        except Exception as e:
            try:
                res.setdefault("publish_errors", []).append(f"upload_return_files: {e}")
            except Exception:
                pass
        # =================== /NEW =========================================================

        simple = {
            "ok": bool(res.get("ok")),
            "result": res.get("result_stdout", "") if res.get("ok") else "",
            "logs": res.get("stdout", ""),
            "error": (res.get("stderr") or res.get("result_stderr") or ""),
            "meta": {
                "job_id": job_id,
                "host": res.get("host"),
                "chosen": res.get("chosen"),
                "prefix_used": res.get("prefix_used"),
                "python": (pyver or self.default_pyver),
                "deps_installed": res.get("installed_versions", {}),
                "golden_exact_name": res.get("golden_exact_name"),
                "timings": res.get("timings", {}),
                "published": res.get("published", {}),
                "publish_errors": res.get("publish_errors", []),
                "started_at": res.get("started_at"),
                "returncode": res.get("result_returncode", None),
                "function_return": res.get("function_return", None),
                # -------- NEW: trace des uploads effectués --------
                "uploaded_files": uploaded_files,
            },
            "raw": res,
        }
        return simple
    
    # -------- Job control: cancel / status / wait --------
    def _get_ref(self, job_id: str):
        """Return ObjectRef for a known job_id if we launched it here."""
        ref = self._jobs.get(job_id)
        if ref is None:
            # Best effort: try to reconstruct from hex if available in this process/version.
            try:
                ref = ray.ObjectRef.from_hex(job_id)  # Ray >= 2.9
            except Exception:
                pass
        return ref

    def cancel(self, job_id: str, force: bool = True, recursive: bool = True) -> bool:
        """
        Cancel a running job. recursive=True propagates to child tasks.
        Returns True if a cancel signal was sent.
        """
        self._ensure_ray()
        ref = self._get_ref(job_id)
        if not ref:
            return False
        try:
            ray.cancel(ref, force=force, recursive=recursive)
            return True
        except Exception:
            return False

    def is_done(self, job_id: str) -> bool:
        """Non-blocking check: True if the job has finished (success or error)."""
        self._ensure_ray()
        ref = self._get_ref(job_id)
        if not ref:
            return False
        # Pas de ray.wait ici (Ray Client bug). On tente un get à timeout quasi nul.
        try:
            ray.get(ref, timeout=1e-6)
            return True
        except ray.exceptions.GetTimeoutError:
            return False
        except Exception:
            return False

    def wait(self, job_id: str, timeout_s: float | None = None) -> bool:
        """
        Block until finished or timeout. Returns True if finished.
        """
        self._ensure_ray()
        ref = self._get_ref(job_id)
        if not ref:
            return False
        # Implémente l'attente via thread pour éviter ray.wait en mode client.
        done = {"v": False}
        exc = {"e": None}

        def _getter():
            try:
                ray.get(ref)
                done["v"] = True
            except Exception as e:
                exc["e"] = e

        th = threading.Thread(target=_getter, daemon=True, name="functory-ray-wait")
        th.start()
        th.join(timeout=timeout_s)
        if exc["e"] is not None:
            return False
        return bool(done["v"])

    def result(self, job_id: str, timeout_s: float | None = None):
        """
        Get the job result dict (the one `_run_in_mamba` returns). May raise if failed.
        """
        self._ensure_ray()
        ref = self._get_ref(job_id)
        if not ref:
            raise RuntimeError("unknown job_id")
        return ray.get(ref, timeout=timeout_s)

    # ---------- Helpers conviviaux (inchangés + ajouts) ----------

    def submit_file(self, path: str,
                    pyver: str | None = None,
                    reqs: str | None = None,
                    encoding: str = "utf-8",
                    **kwargs) -> dict:
        """Charge un .py et l’envoie comme code inline (mode historique)."""
        p = pathlib.Path(path)
        code = p.read_text(encoding=encoding)
        return self.submit(code=code, pyver=pyver, reqs=reqs, **kwargs)

    def submit_bundle(self, bundle_path: str,
                      entrypoint: str = "main.py",
                      pyver: str | None = None,
                      reqs: str | None = None,
                      stream: bool = True,
                      on_event=None,
                      run_args: list | None = None,
                      only_main: bool = False,
                      main_args: list | None = None,
                      main_kwargs: dict | None = None,
                      **kwargs) -> dict:
        """
        Exécute un dossier/.zip :
          - par défaut en tant que script (entrypoint),
          - si only_main=True, appelle uniquement main() avec main_args/main_kwargs.
        """
        return self.submit(
            code=None,
            pyver=pyver,
            reqs=reqs,
            stream=stream,
            on_event=on_event,
            bundle_path=bundle_path,
            entrypoint=entrypoint,
            run_args=run_args or [],
            only_main=only_main,
            main_args=main_args or [],
            main_kwargs=main_kwargs or {},
            **kwargs
        )

    # Appel d’une fonction arbitraire (ex: "mypkg.app:main")
    def submit_func(self, bundle_path: str,
                    function: str,                 # ex: "pkg.mod:main" ou "main" (module déduit d'entrypoint)
                    entrypoint: str = "main.py",
                    func_args: list | None = None,
                    func_kwargs: dict | None = None,
                    pyver: str | None = None,
                    reqs: str | None = None,
                    stream: bool = True,
                    on_event=None,
                    **kwargs) -> dict:
        return self.submit(
            code=None,
            pyver=pyver,
            reqs=reqs,
            stream=stream,
            on_event=on_event,
            bundle_path=bundle_path,
            entrypoint=entrypoint,
            function=function,
            func_args=func_args or [],
            func_kwargs=func_kwargs or {},
            **kwargs
        )

    # Alias pratiques pour "main"
    def submit_main_bundle(self, bundle_path: str,
                           entrypoint: str = "main.py",
                           main_args: list | None = None,
                           main_kwargs: dict | None = None,
                           **kwargs) -> dict:
        """Appelle la fonction 'main' du module correspondant à entrypoint dans un dossier/.zip."""
        return self.submit_func(
            bundle_path=bundle_path,
            function="main",
            entrypoint=entrypoint,
            func_args=main_args or [],
            func_kwargs=main_kwargs or {},
            **kwargs
        )

    def submit_main_file(self, file_path: str,
                         main_args: list | None = None,
                         main_kwargs: dict | None = None,
                         **kwargs) -> dict:
        """
        Appelle la fonction 'main' d'un fichier .py isolé.
        Le fichier est zippé en mémoire et exécuté côté worker.
        """
        return self.submit_func(
            bundle_path=file_path,
            function="main",
            entrypoint=pathlib.Path(file_path).name,
            func_args=main_args or [],
            func_kwargs=main_kwargs or {},
            **kwargs
        )

    def push_golden(self, pyver: str, reqs: str = "", publish_mode: str = None):
        """Construit et publie une golden image pour (pyver, reqs)."""
        if publish_mode is None:
            publish_mode = self.publish_mode
        code = f"""print("[FUNCTORY] Building golden for {pyver} :: {reqs}")"""
        return self.submit(
            code=code,
            pyver=pyver,
            reqs=reqs,
            publish_mode=publish_mode,
            force_publish=True,
            stream=True,
        )
