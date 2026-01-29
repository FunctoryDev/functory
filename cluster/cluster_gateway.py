# cluster/cluster_gateway.py — Functory Cluster Gateway (EXECUTOR MODE)
from __future__ import annotations

import os
import ipaddress
import asyncio
import json
import base64
import tempfile
import zipfile
import io
import shutil
from typing import Optional, Dict, Any, Callable, Tuple

from fastapi import FastAPI, HTTPException, Request, Header, Body, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import httpx  # ajouté pour bundle_url / file_url
import time
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from urllib.parse import urlparse


try:
    from dotenv import load_dotenv
    load_dotenv()  # utile en dev local; inutile en Docker/ systemd qui injectent déjà l'env
except Exception:
    pass


# ---- Ray client (ton fichier) -----------------------------------------------
# Assure-toi que l'import pointe bien vers ton module réel
from client_ray.client.functory_ray_client import FunctoryRayClient



# -----------------------------------------------------------------------------
#                                   CONFIG
# -----------------------------------------------------------------------------
APP_NAME = os.getenv("SK_APP_NAME", "Functory Cluster Gateway (Executor)")
PORT = int(os.getenv("SK_GATEWAY_PORT", "8787"))

# Réseau & sécurité
TRUSTED_CIDRS = [c.strip() for c in os.getenv("SK_TRUSTED_CIDRS", "").split(",") if c.strip()]
REQUIRE_API_KEY = (os.getenv("SK_REQUIRE_API_KEY", "1").strip().lower() in ("1", "true", "yes"))
API_KEY_STATIC = os.getenv("SK_API_KEY", "")  # simple shared key (sinon branche ton auth maison)

# Construction du client Ray (toutes options surchargables par env)
RAY_ADDR = os.getenv("SK_RAY_ADDR") or "ray://localhost:31001"
MICROMAMBA_BIN = os.getenv("SK_MICROMAMBA_BIN") or "/usr/local/bin/micromamba"
GOLDEN_ROOT = os.getenv("SK_GOLDEN_ROOT") or "/opt/conda/golden-envs-zipped"
ENV_ROOT = os.getenv("SK_ENV_ROOT") or "/tmp/functory-envs"
TMP_ROOT = os.getenv("SK_TMP_ROOT") or "/tmp/functory-tmp"
DEFAULT_PYVER = os.getenv("SK_DEFAULT_PYVER") or "3.12.3"
DEFAULT_REQS = os.getenv("SK_DEFAULT_REQS") or "numpy==2.1.1 pandas==2.2.2"
PUBLISH_AFTER_RUN = (os.getenv("SK_PUBLISH_AFTER_RUN", "1").strip().lower() in ("1", "true", "yes"))
PUBLISH_MODE = os.getenv("SK_PUBLISH_MODE") or "explicit+sqsh"
CLEANUP = (os.getenv("SK_CLEANUP", "1").strip().lower() in ("1", "true", "yes"))

# -------------------------- MINIO TCP FORWARDER ------------------------------
# Active un petit proxy TCP vers MinIO sur un port local libre.
# Config via env :
#   SK_MINIO_PROXY_ENABLE=1|0
#   SK_MINIO_PROXY_TARGET=http://localhost:9000
#   SK_MINIO_PROXY_HOST=0.0.0.0
#   SK_MINIO_PROXY_PORT=0   (0 => port éphémère auto-choisi)
MINIO_PROXY_ENABLE = (os.getenv("SK_MINIO_PROXY_ENABLE", "1").strip().lower() in ("1", "true", "yes"))
MINIO_PROXY_TARGET = os.getenv("SK_MINIO_PROXY_TARGET", "http://localhost:9000")
MINIO_PROXY_HOST = os.getenv("SK_MINIO_PROXY_HOST", "0.0.0.0")
MINIO_PROXY_PORT_CFG = int(os.getenv("SK_MINIO_PROXY_PORT", "0"))  # 0 => OS choisis un port libre
_minio_proxy: Dict[str, Any] = {"server": None, "port": None, "target": MINIO_PROXY_TARGET}

# -----------------------------------------------------------------------------
#                              APP & MIDDLEWARES
# -----------------------------------------------------------------------------
app = FastAPI(title=APP_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

# --------------------------- PROMETHEUS METRICS ------------------------------
# Labels à faible cardinalité (méthode + chemin "templated")
REQUESTS = Counter(
    "functory_gateway_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "code"],
)
LATENCY = Histogram(
    "functory_gateway_request_latency_seconds",
    "Request latency in seconds",
    ["method", "path"],
)
RAY_WORKERS = Gauge(
    "functory_ray_workers",
    "Ray workers by state",
    ["state"],
)
RAY_NODES = Gauge(
    "functory_ray_nodes_total",
    "Number of Ray nodes seen by the gateway",
)

# -----------------------------------------------------------------------------
#                                HELPERS
# -----------------------------------------------------------------------------
def _ip_allowed(ip: str) -> bool:
    if not TRUSTED_CIDRS:
        return True
    try:
        ip_obj = ipaddress.ip_address(ip.split("%")[0])  # strip '%ifname' if any
        for cidr in TRUSTED_CIDRS:
            if ip_obj in ipaddress.ip_network(cidr, strict=False):
                return True
        return ip_obj.is_loopback
    except Exception:
        return False

@app.middleware("http")
async def enforce_trusted_clients(request: Request, call_next):
    client_ip = request.client.host if request.client else "0.0.0.0"
    if not _ip_allowed(client_ip):
        raise HTTPException(403, f"Client IP {client_ip} not allowed")
    return await call_next(request)

# Middleware métriques (latence + compteur)
@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    started = time.perf_counter()
    resp = None
    try:
        resp = await call_next(request)
        return resp
    finally:
        dur = time.perf_counter() - started
        route = request.scope.get("route")
        # Utilise le chemin "templated" FastAPI (faible cardinalité)
        path_tmpl = getattr(route, "path", request.url.path) if route else request.url.path
        method = request.method
        code = getattr(resp, "status_code", 500)
        LATENCY.labels(method=method, path=path_tmpl).observe(dur)
        REQUESTS.labels(method=method, path=path_tmpl, code=str(code)).inc()

def _require_api_key(x_api_key: Optional[str], authorization: Optional[str]) -> None:
    if not REQUIRE_API_KEY:
        return
    # Simple stratégie: X-API-Key ou Authorization: Bearer
    provided = None
    if x_api_key:
        provided = x_api_key.strip()
    elif authorization and authorization.strip().lower().startswith("bearer "):
        provided = authorization.strip().split(" ", 1)[1]
    if not provided or (API_KEY_STATIC and provided != API_KEY_STATIC):
        raise HTTPException(401, "Unauthorized (missing or bad API key)")

# Singleton Ray client (lazy)
_ray: FunctoryRayClient | None = None
def ray_client() -> FunctoryRayClient:
    global _ray
    if _ray is None:
        _ray = FunctoryRayClient(
            ray_addr=RAY_ADDR,
            micromamba_bin=MICROMAMBA_BIN,
            golden_root=GOLDEN_ROOT,
            env_root=ENV_ROOT,
            tmp_root=TMP_ROOT,
            default_pyver=DEFAULT_PYVER,
            default_reqs=DEFAULT_REQS,
            publish_after_run=PUBLISH_AFTER_RUN,
            publish_mode=PUBLISH_MODE,
            cleanup=CLEANUP,
            auto_init_ray=True,
        )
    return _ray

def _extract_output_overrides(
    body: Dict[str, Any],
    *,
    x_tenant: Optional[str] = None,
    x_user: Optional[str] = None,
    x_target: Optional[str] = None,
    x_owner: Optional[str] = None,
    x_kind: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    """
    Source des overrides (priorité décroissante):
      - headers X-SK-*
      - body.output.{tenant_id,user_id,target,owner_id,asset_kind}
    """
    out = (body.get("output") or {}) if isinstance(body, dict) else {}
    return {
        "tenant_id": (x_tenant or out.get("tenant_id") or "").strip() or None,
        "user_id":   (x_user   or out.get("user_id")   or "").strip() or None,
        "target":    (x_target or out.get("target")    or out.get("target_bucket") or "").strip() or None,
        "owner_id":  (x_owner  or out.get("owner_id")  or "").strip() or None,
        "asset_kind":(x_kind   or out.get("asset_kind")or "").strip() or None,
    }

def _build_rc_with_overrides(output: Dict[str, Optional[str]]) -> FunctoryRayClient:
    """
    Crée un FunctoryRayClient dédié à la requête et adapte:
      - _choose_bucket_key pour utiliser tenant/user/target fournis
      - _upload_files_in_return pour chronométrer l'upload (upload_metrics)
    Pas de variable d'env globale => pas de race condition.
    """
    rc = FunctoryRayClient(
        ray_addr=RAY_ADDR,
        micromamba_bin=MICROMAMBA_BIN,
        golden_root=GOLDEN_ROOT,
        env_root=ENV_ROOT,
        tmp_root=TMP_ROOT,
        default_pyver=DEFAULT_PYVER,
        default_reqs=DEFAULT_REQS,
        publish_after_run=PUBLISH_AFTER_RUN,
        publish_mode=PUBLISH_MODE,
        cleanup=CLEANUP,
        auto_init_ray=True,
    )

    # --- monkey-patch _choose_bucket_key en respectant la logique d’origine
    #     mais en injectant tenant/user/target si fournis dans `output`.
    orig_choose = rc._choose_bucket_key

    tenant_override = output.get("tenant_id")
    user_override   = output.get("user_id")
    target_override = output.get("target")  # "tmp" | "public" | "private" | nom de bucket

    def _choose_bucket_key_override(filename: str, *, content_bytes: bytes = b"", sha256: str | None = None) -> Tuple[str, str]:
        import os, json, datetime, hashlib, uuid

        # 1) bucket
        class_root = None
        bucket = ""

        if target_override:
            if target_override in ("tmp", "public", "private"):
                class_root = target_override
                try:
                    mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
                    if target_override in mappings and mappings[target_override].get("bucket"):
                        bucket = mappings[target_override]["bucket"]
                except Exception:
                    pass
                if not bucket:
                    bucket = target_override
            else:
                bucket = target_override
        else:
            # fallback : logique d’origine (env DEFAULT_BUCKET / MAPPINGS_JSON / public → tmp)
            try_bucket = (os.environ.get("DEFAULT_BUCKET") or "").strip()
            if not try_bucket:
                try:
                    mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
                    if "public" in mappings and mappings["public"].get("bucket"):
                        try_bucket = mappings["public"]["bucket"]
                except Exception:
                    pass
            bucket = try_bucket or "uploads"

        # 2) éléments de chemin
        now = datetime.datetime.utcnow()
        year = now.strftime("%Y")
        month = now.strftime("%m")

        tenant = (tenant_override or os.environ.get("SK_TENANT_ID") or "unknown-tenant").strip()
        
        user   = (user_override   or os.environ.get("SK_USER_ID")   or "unknown-user").strip()

        if content_bytes:
            hash_hex = hashlib.md5(content_bytes).hexdigest()
        elif sha256:
            hash_hex = sha256[:32]
        else:
            hash_hex = uuid.uuid4().hex

        fname = filename or "file.bin"
        safe  = "".join(c if c.isalnum() or c in "._- " else "_" for c in fname)

        # 3) key (si class_root présent, on omet "tmp/")
        if class_root in ("tmp", "public", "private"):
            key = f"{tenant}/function_upload/{year}/{month}/{user}/{hash_hex}/{safe}"
        else:
            key = f"{tenant}/function_upload/{year}/{month}/{user}/{hash_hex}/{safe}"

        return bucket, key

    rc._choose_bucket_key = _choose_bucket_key_override  # type: ignore

    # --- monkey-patch _upload_files_in_return pour mesurer les temps
    orig_upload = rc._upload_files_in_return
    def _timed_upload(obj):
        t0 = time.perf_counter()
        new_obj, uploaded = orig_upload(obj)
        dt = time.perf_counter() - t0
        try:
            total_bytes = sum(int((u or {}).get("size") or 0) for u in (uploaded or []))
        except Exception:
            total_bytes = 0
        rc._last_upload_metrics = {"count": len(uploaded or []), "bytes": int(total_bytes), "seconds": float(dt)}
        return new_obj, uploaded
    rc._upload_files_in_return = _timed_upload  # type: ignore

    return rc

def _attach_upload_metrics(res: Dict[str, Any], rc: FunctoryRayClient) -> Dict[str, Any]:
    try:
        upm = getattr(rc, "_last_upload_metrics", None)
        if upm:
            res.setdefault("meta", {}).update({"upload_metrics": upm})
    except Exception:
        pass
    return res

# ----------------------- TCP forwarder (MinIO) --------------------------------
async def _start_minio_forwarder():
    """
    Démarre un petit proxy TCP : [MINIO_PROXY_HOST]:<port_libre> -> MINIO_PROXY_TARGET
    """
    if not MINIO_PROXY_ENABLE:
        return

    t = MINIO_PROXY_TARGET
    parsed = urlparse(t if "://" in t else f"http://{t}")
    remote_host = parsed.hostname or "localhost"
    remote_port = parsed.port or (443 if parsed.scheme == "https" else 80)

    async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    break
                writer.write(data)
                await writer.drain()
        except Exception:
            # on ferme silencieusement
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def _handle_client(client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter):
        # Filtrage IP identique au gateway
        try:
            peer = client_writer.get_extra_info("peername")
            client_ip = (peer[0] if isinstance(peer, (list, tuple)) else "0.0.0.0") if peer else "0.0.0.0"
            if not _ip_allowed(client_ip):
                try:
                    client_writer.close()
                    await client_writer.wait_closed()
                finally:
                    return
        except Exception:
            pass

        try:
            remote_reader, remote_writer = await asyncio.open_connection(remote_host, remote_port)
        except Exception:
            # Impossible de joindre MinIO
            try:
                client_writer.close()
                await client_writer.wait_closed()
            finally:
                return

        # pompe bidirectionnelle
        await asyncio.gather(
            _pipe(client_reader, remote_writer),
            _pipe(remote_reader, client_writer),
        )

    server = await asyncio.start_server(_handle_client, host=MINIO_PROXY_HOST, port=MINIO_PROXY_PORT_CFG)
    # Récupère le port réellement choisi (utile si port=0)
    sock = server.sockets[0] if server.sockets else None
    chosen_port = sock.getsockname()[1] if sock else None
    _minio_proxy.update({"server": server, "port": chosen_port, "target": f"{remote_host}:{remote_port}"})
    print(f"[minio-proxy] Listening on {MINIO_PROXY_HOST}:{chosen_port} -> {remote_host}:{remote_port}")

@app.on_event("startup")
async def _on_startup():
    # Démarre le forwarder MinIO en tâche de fond
    await _start_minio_forwarder()

@app.on_event("shutdown")
async def _on_shutdown():
    srv = _minio_proxy.get("server")
    if srv:
        srv.close()
        try:
            await srv.wait_closed()
        except Exception:
            pass

# ----------------------------- I/O helpers -----------------------------------
async def _download_bytes(url: str, timeout: float = 120.0) -> bytes:
    async with httpx.AsyncClient(timeout=timeout) as c:
        r = await c.get(url)
        r.raise_for_status()
        return r.content

def _extract_zip_bytes_to_tmpdir(data: bytes, prefix: str = "sk_bundle_") -> str:
    tmpdir = tempfile.mkdtemp(prefix=prefix)
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as z:
            z.extractall(tmpdir)
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise
    return tmpdir

def _write_bytes_to_tmpfile(data: bytes, filename: str = "main.py", prefix: str = "sk_file_") -> str:
    tmpdir = tempfile.mkdtemp(prefix=prefix)
    path = os.path.join(tmpdir, filename)
    try:
        with open(path, "wb") as f:
            f.write(data)
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise
    return path

async def _resolve_bundle_dir_from_body(body: Dict[str, Any]) -> Tuple[Optional[str], Optional[Callable[[], None]]]:
    """
    Retourne (bundle_path_evaluable, cleanup_fn)
    Priorité:
      1) bundle_zip_b64 (base64 du zip)
      2) bundle_url (URL d'un zip)
      3) bundle_path (path local déjà présent)
    Si on crée un tmpdir, cleanup_fn supprime ce tmpdir.
    """
    bundle_zip_b64 = body.get("bundle_zip_b64")
    bundle_url = body.get("bundle_url")
    bundle_path = body.get("bundle_path")

    if bundle_zip_b64:
        try:
            raw = base64.b64decode(bundle_zip_b64)
        except Exception:
            raise HTTPException(400, "Invalid 'bundle_zip_b64' (base64 decode failed)")
        tmpdir = _extract_zip_bytes_to_tmpdir(raw, prefix="sk_bundle_b64_")
        return tmpdir, (lambda: shutil.rmtree(tmpdir, ignore_errors=True))

    if bundle_url:
        try:
            raw = await _download_bytes(bundle_url)
        except httpx.HTTPError as e:
            raise HTTPException(400, f"Failed to download 'bundle_url': {e}")
        tmpdir = _extract_zip_bytes_to_tmpdir(raw, prefix="sk_bundle_url_")
        return tmpdir, (lambda: shutil.rmtree(tmpdir, ignore_errors=True))

    if bundle_path:
        return bundle_path, None

    return None, None

async def _resolve_file_path_from_body(
    body: Dict[str, Any],
    *,
    path_key: str = "path",
    code_key: str = "code",
    file_b64_key: str = "file_b64",
    file_url_key: str = "file_url",
    default_filename: str = "main.py",
) -> Tuple[Optional[str], Optional[Callable[[], None]]]:
    """
    Retourne (file_path_evaluable, cleanup_fn)
    Priorité:
      1) file_b64 (base64 d'un fichier .py)
      2) file_url (URL d'un .py)
      3) code (string → écrit dans main.py)
      4) path/file_path
    """
    file_b64 = body.get(file_b64_key)
    file_url = body.get(file_url_key)
    code = body.get(code_key)
    path = body.get(path_key)

    if file_b64:
        try:
            raw = base64.b64decode(file_b64)
        except Exception:
            raise HTTPException(400, "Invalid 'file_b64' (base64 decode failed)")
        fpath = _write_bytes_to_tmpfile(raw, filename=default_filename, prefix="sk_file_b64_")
        tmpdir = os.path.dirname(fpath)
        return fpath, (lambda: shutil.rmtree(tmpdir, ignore_errors=True))

    if file_url:
        try:
            raw = await _download_bytes(file_url)
        except httpx.HTTPError as e:
            raise HTTPException(400, f"Failed to download 'file_url': {e}")
        fpath = _write_bytes_to_tmpfile(raw, filename=default_filename, prefix="sk_file_url_")
        tmpdir = os.path.dirname(fpath)
        return fpath, (lambda: shutil.rmtree(tmpdir, ignore_errors=True))

    if code is not None:
        raw = code.encode("utf-8")
        fpath = _write_bytes_to_tmpfile(raw, filename=default_filename, prefix="sk_file_code_")
        tmpdir = os.path.dirname(fpath)
        return fpath, (lambda: shutil.rmtree(tmpdir, ignore_errors=True))

    if path:
        return path, None

    return None, None

# ---- Streaming (SSE) --------------------------------------------------------
async def _stream_submit(
    invoke_with_cb: Callable[[Callable[[dict], None]], dict],
    cleanup_fn: Optional[Callable[[], None]] = None
):
    """
    Transforme un appel bloquant (submit avec stream=True + callback) en flux SSE.
    Ajout:
      - headers anti-buffering (X-Accel-Buffering, no-transform, keep-alive)
      - préambule SSE (":" ligne) pour réveiller proxies
      - heartbeat périodique pour maintenir le flux
    """
    q: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    # callback thread-safe vers la boucle ASGI
    def _cb(evt: dict):
        loop.call_soon_threadsafe(q.put_nowait, {"type": "event", "data": evt})

    def _runner():
        try:
            res = invoke_with_cb(_cb)
            asyncio.run_coroutine_threadsafe(q.put({"type": "final", "data": res}), loop)
        except Exception as e:
            err = {"ok": False, "error": str(e)}
            asyncio.run_coroutine_threadsafe(q.put({"type": "final", "data": err}), loop)
        finally:
            if cleanup_fn:
                try:
                    cleanup_fn()
                except Exception:
                    pass

    # exécuter l’invocation côté thread pour ne pas bloquer l’event loop
    loop.run_in_executor(None, _runner)

    async def _gen():
        # préambule SSE pour “désamorcer” le buffering de certains proxies
        yield b": functory-sse\n\n"
        HEARTBEAT = 10.0  # secondes
        try:
            while True:
                try:
                    item = await asyncio.wait_for(q.get(), timeout=HEARTBEAT)
                    # frame SSE
                    yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n".encode("utf-8")
                    # petit yield pour pousser le flush côté serveur
                    await asyncio.sleep(0)
                    if item.get("type") == "final":
                        break
                except asyncio.TimeoutError:
                    # heartbeat périodique pour garder la connexion “chaude”
                    yield b": hb\n\n"
                    await asyncio.sleep(0)
        finally:
            # cleanup déjà géré dans le thread _runner
            pass

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # nginx: désactive le proxy_buffering
        },
    )

# -----------------------------------------------------------------------------
#                                  ROUTES
# -----------------------------------------------------------------------------

@app.get("/gateway/health")
async def health():
    return {
        "ok": True,
        "app": APP_NAME,
        "ray_addr": RAY_ADDR,
        "require_api_key": REQUIRE_API_KEY,
        "trusted_cidrs": TRUSTED_CIDRS or ["*"],
        "minio_proxy": {
            "enabled": MINIO_PROXY_ENABLE,
            "listen_host": MINIO_PROXY_HOST,
            "listen_port": _minio_proxy.get("port"),
            "target": _minio_proxy.get("target"),
        },
    }

# Endpoint pratique pour connaître rapidement le port choisi
@app.get("/gateway/minio-proxy")
def minio_proxy_info():
    return {
        "ok": True,
        "enabled": MINIO_PROXY_ENABLE,
        "listen_host": MINIO_PROXY_HOST,
        "listen_port": _minio_proxy.get("port"),
        "target": _minio_proxy.get("target"),
    }

# Endpoint Prometheus
@app.get("/metrics")
def prometheus_metrics():
    # Option: exporter aussi des jauges "Ray" au moment du scrape
    if (os.getenv("SK_EXPORT_RAY_METRICS", "1").strip().lower() in ("1", "true", "yes")):
        try:
            rc = ray_client()
            counts = rc.get_worker_counts() or {}
            RAY_WORKERS.labels(state="total").set(int(counts.get("total", 0)))
            RAY_WORKERS.labels(state="alive").set(int(counts.get("alive", 0)))
            RAY_WORKERS.labels(state="pending").set(int(counts.get("pending", 0)))
            nodes = rc._list_nodes_state() or []
            RAY_NODES.set(len(nodes))
        except Exception:
            # Ne jamais casser l'exposition /metrics
            pass
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

# ========================== METRICS / INSIGHTS ===============================

@app.get("/gateway/ray/workers/summary")
async def workers_summary(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    _require_api_key(x_api_key, authorization)
    rc = ray_client()
    snap = rc.current_worker_snapshot()
    return {"ok": True, **snap}

@app.get("/gateway/ray/workers/counts")
async def workers_counts(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    _require_api_key(x_api_key, authorization)
    rc = ray_client()
    return {"ok": True, **rc.get_worker_counts()}

@app.get("/gateway/ray/resources")
async def resources(
    name: str = Query(default="CPU", description="Resource name: CPU or GPU"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    _require_api_key(x_api_key, authorization)
    rc = ray_client()
    data = rc._cluster_resource_totals(name)
    return {"ok": True, "resource": name, **data}

@app.get("/gateway/ray/nodes")
async def nodes(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    _require_api_key(x_api_key, authorization)
    rc = ray_client()
    data = rc._list_nodes_state()
    return {"ok": True, "items": data}

# ============================== SUBMISSIONS ==================================

# --- 1) submit (générique) ---------------------------------------------------
@app.post("/gateway/submit")
async def submit_generic(
    body: Dict[str, Any] = Body(default_factory=dict),
    stream: bool = Query(default=False),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    # --- nouveaux headers pour piloter le saving S3 côté gateway ---
    x_sk_tenant_id: Optional[str] = Header(default=None, alias="X-SK-Tenant-Id"),
    x_sk_user_id: Optional[str]   = Header(default=None, alias="X-SK-User-Id"),
    x_sk_output_target: Optional[str] = Header(default=None, alias="X-SK-Output-Target"),  # "tmp" | "public" | "private" | <bucket>
):
    """
    Body attendu (flexible):
      - code: str (mode code inline)
      - ou bundle_path: str + entrypoint?: str + run_args?: list[str] (mode script)
      - ou function: "pkg.mod:func" + bundle_path + entrypoint? + func_args? + func_kwargs? (mode fonction)
      - ⬆️ Extensions: bundle_zip_b64 (zip base64) OU bundle_url (URL zip)
      - pyver?: str, reqs?: str
      - publish_mode?: str, force_publish?: bool
      - only_main?: bool, main_args?: list, main_kwargs?: dict

    Overrides de sortie (pour le saving des artefacts) — priorité: headers > body.output
      - Headers:
          X-SK-Tenant-Id, X-SK-User-Id, X-SK-Output-Target
      - Body:
          { "output": { "tenant_id": "...", "user_id": "...", "target": "tmp|public|private|<bucket>" } }
    """
    _require_api_key(x_api_key, authorization)

    # Prépare éventuellement un tmpdir pour bundle_zip_b64 / bundle_url
    resolved_bundle_path, cleanup_fn = await _resolve_bundle_dir_from_body(body)
    if resolved_bundle_path:
        body = dict(body)  # copy
        body["bundle_path"] = resolved_bundle_path

    # ---- Overrides (tenant/user/target) depuis headers et/ou body.output
    out = (body.get("output") or {}) if isinstance(body, dict) else {}
    tenant_override = (x_sk_tenant_id or out.get("tenant_id") or "").strip() or None
    user_override   = (x_sk_user_id   or out.get("user_id")   or "").strip() or None
    target_override = (x_sk_output_target or out.get("target") or out.get("target_bucket") or "").strip() or None
    # target_override: "tmp" | "public" | "private" | "<bucket_name>"

    # ---- Client Ray "par requête" (évite les races d'env) + monkey-patches
    rc = FunctoryRayClient(
        ray_addr=RAY_ADDR,
        micromamba_bin=MICROMAMBA_BIN,
        golden_root=GOLDEN_ROOT,
        env_root=ENV_ROOT,
        tmp_root=TMP_ROOT,
        default_pyver=DEFAULT_PYVER,
        default_reqs=DEFAULT_REQS,
        publish_after_run=PUBLISH_AFTER_RUN,
        publish_mode=PUBLISH_MODE,
        cleanup=CLEANUP,
        auto_init_ray=True,
    )

    # Patch _choose_bucket_key pour injecter tenant/user/target sans dépendre des env process-wide
    def _choose_bucket_key_override(filename: str, *, content_bytes: bytes = b"", sha256: str | None = None):
        import os, json, datetime, hashlib, uuid
        # 1) Choix du bucket/cible
        class_root = None
        bucket = ""
        if target_override:
            if target_override in ("tmp", "public", "private"):
                class_root = target_override
                try:
                    mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
                    if target_override in mappings and mappings[target_override].get("bucket"):
                        bucket = mappings[target_override]["bucket"]
                except Exception:
                    pass
                if not bucket:
                    bucket = target_override  # fallback: le nom logique == nom de bucket
            else:
                bucket = target_override
        else:
            # fallback: logique d’origine (DEFAULT_BUCKET → mappings → "uploads")
            try_bucket = (os.environ.get("DEFAULT_BUCKET") or "").strip()
            if not try_bucket:
                try:
                    mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
                    if "public" in mappings and mappings["public"].get("bucket"):
                        try_bucket = mappings["public"]["bucket"]
                except Exception:
                    pass
            bucket = try_bucket or "uploads"

        # 2) Eléments de chemin
        now = datetime.datetime.utcnow()
        year = now.strftime("%Y")
        month = now.strftime("%m")
        
        tenant = (tenant_override or os.environ.get("SK_TENANT_ID") or "unknown-tenant").strip()
        user   = (user_override   or os.environ.get("SK_USER_ID")   or "unknown-user").strip()
        print("le tenant en question", tenant)

        if content_bytes:
            hash_hex = hashlib.md5(content_bytes).hexdigest()
        elif sha256:
            hash_hex = sha256[:32]
        else:
            hash_hex = uuid.uuid4().hex

        fname = filename or "file.bin"
        safe  = "".join(c if c.isalnum() or c in "._- " else "_" for c in fname)

        # 3) key (si class_root est logique, on omet le préfixe "tmp/")
        if class_root in ("tmp", "public", "private"):
            key = f"{tenant}/function_upload/{year}/{month}/{user}/{hash_hex}/{safe}"
        else:
            key = f"{tenant}/function_upload/{year}/{month}/{user}/{hash_hex}/{safe}"

        return bucket, key

    rc._choose_bucket_key = _choose_bucket_key_override  # type: ignore

    # Patch _upload_files_in_return pour mesurer le temps d'upload (exposé plus bas dans meta.upload_metrics)
    orig_upload = rc._upload_files_in_return
    def _timed_upload(obj):
        t0 = time.perf_counter()
        new_obj, uploaded = orig_upload(obj)
        dt = time.perf_counter() - t0
        try:
            total_bytes = sum(int((u or {}).get("size") or 0) for u in (uploaded or []))
        except Exception:
            total_bytes = 0
        rc._last_upload_metrics = {"count": len(uploaded or []), "bytes": int(total_bytes), "seconds": float(dt)}
        return new_obj, uploaded
    rc._upload_files_in_return = _timed_upload  # type: ignore

    def _call(cb=None):
        res = rc.submit(
            code=body.get("code"),
            pyver=body.get("pyver"),
            reqs=body.get("reqs"),
            stream=True,
            on_event=cb,
            publish_mode=body.get("publish_mode"),
            force_publish=bool(body.get("force_publish", False)),
            bundle_path=body.get("bundle_path"),
            entrypoint=body.get("entrypoint"),
            run_args=body.get("run_args") or [],
            function=body.get("function"),
            func_args=body.get("func_args") or [],
            func_kwargs=body.get("func_kwargs") or {},
            only_main=bool(body.get("only_main", False)),
            main_args=body.get("main_args") or [],
            main_kwargs=body.get("main_kwargs") or {},
        )
        # Attache les métriques d’upload (si présentes)
        try:
            upm = getattr(rc, "_last_upload_metrics", None)
            if upm:
                res.setdefault("meta", {}).update({"upload_metrics": upm})
        except Exception:
            pass
        return res

    if stream:
        return await _stream_submit(lambda cb: _call(cb), cleanup_fn)
    else:
        try:
            res = _call(cb=None)
            return JSONResponse(res)
        finally:
            if cleanup_fn:
                try:
                    cleanup_fn()
                except Exception:
                    pass

# --- 2) submit_file (.py en code inline) -------------------------------------
@app.post("/gateway/submit-file")
async def submit_file(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Body:
      - path: str (chemin du .py lisible par le gateway)
      - ⬆️ Extensions:
          * file_b64: str (base64 d'un .py)
          * file_url: str (URL vers un .py)
          * code: str (contenu text → écrit dans main.py)
          * filename?: str (par défaut 'main.py' pour file_b64/file_url/code)
      - pyver?: str, reqs?: str
      - (autres kwargs de submit(...) acceptés et passés au client)
    """
    _require_api_key(x_api_key, authorization)
    rc = ray_client()

    # Résout vers un vrai fichier local si besoin
    filename = body.get("filename") or "main.py"
    resolved_file_path, cleanup_fn = await _resolve_file_path_from_body(
        body, path_key="path", default_filename=filename
    )
    if not resolved_file_path:
        raise HTTPException(400, "Missing 'path' (or provide 'file_b64' / 'file_url' / 'code')")

    try:
        res = rc.submit_file(
            path=resolved_file_path,
            pyver=body.get("pyver"),
            reqs=body.get("reqs"),
            encoding=body.get("encoding") or "utf-8",
            stream=bool(body.get("stream", True)),
        )
        return JSONResponse(res)
    finally:
        if cleanup_fn:
            try:
                cleanup_fn()
            except Exception:
                pass

# --- 3) submit_bundle (script par entrypoint) --------------------------------
@app.post("/gateway/submit-bundle")
async def submit_bundle(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Body:
      - bundle_path: str (dossier ou zip déjà décompressé)
      - ⬆️ Extensions: bundle_zip_b64 (zip base64) OU bundle_url (URL zip)
      - entrypoint?: str = "main.py"
      - run_args?: list[str]
      - only_main?: bool
      - main_args?: list, main_kwargs?: dict
      - pyver?, reqs?, stream?
    """
    _require_api_key(x_api_key, authorization)
    rc = ray_client()

    bundle_path, cleanup_fn = await _resolve_bundle_dir_from_body(body)
    if not bundle_path:
        raise HTTPException(400, "Missing 'bundle_path' (or 'bundle_zip_b64' / 'bundle_url')")

    try:
        res = rc.submit_bundle(
            bundle_path=bundle_path,
            entrypoint=body.get("entrypoint") or "main.py",
            pyver=body.get("pyver"),
            reqs=body.get("reqs"),
            stream=bool(body.get("stream", True)),
            run_args=body.get("run_args") or [],
            only_main=bool(body.get("only_main", False)),
            main_args=body.get("main_args") or [],
            main_kwargs=body.get("main_kwargs") or {},
        )
        return JSONResponse(res)
    finally:
        if cleanup_fn:
            try:
                cleanup_fn()
            except Exception:
                pass

# --- 4) submit_func (appel direct d'une fonction) ----------------------------
@app.post("/gateway/submit-func")
async def submit_func(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Body:
      - bundle_path: str  (ou ⬆️ bundle_zip_b64 / bundle_url)
      - function: str  (ex: "pkg.mod:main" ou "main")
      - entrypoint?: str = "main.py"
      - func_args?: list, func_kwargs?: dict
      - pyver?, reqs?, stream?
    """
    _require_api_key(x_api_key, authorization)
    rc = ray_client()

    bundle_path, cleanup_fn = await _resolve_bundle_dir_from_body(body)
    function = body.get("function")
    if not bundle_path or not function:
        raise HTTPException(400, "Missing 'bundle_path' (or 'bundle_zip_b64' / 'bundle_url') or 'function'")

    try:
        res = rc.submit_func(
            bundle_path=bundle_path,
            function=function,
            entrypoint=body.get("entrypoint") or "main.py",
            func_args=body.get("func_args") or [],
            func_kwargs=body.get("func_kwargs") or {},
            pyver=body.get("pyver"),
            reqs=body.get("reqs"),
            stream=bool(body.get("stream", True)),
        )
        return JSONResponse(res)
    finally:
        if cleanup_fn:
            try:
                cleanup_fn()
            except Exception:
                pass

# --- 5) submit_main_bundle (alias pratique) ----------------------------------
@app.post("/gateway/submit-main-bundle")
async def submit_main_bundle(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Body:
      - bundle_path: str  (dossier)
      - ⬆️ Extensions: bundle_zip_b64 (zip base64) OU bundle_url (URL zip)
      - entrypoint?: str = "main.py"
      - main_args?: list, main_kwargs?: dict
      - pyver?, reqs?, stream?
    """
    _require_api_key(x_api_key, authorization)
    rc = ray_client()

    bundle_path, cleanup_fn = await _resolve_bundle_dir_from_body(body)
    if not bundle_path:
        raise HTTPException(400, "Missing 'bundle_path' (ou 'bundle_zip_b64' / 'bundle_url')")

    try:
        res = rc.submit_main_bundle(
            bundle_path=bundle_path,
            entrypoint=body.get("entrypoint") or "main.py",
            main_args=body.get("main_args") or [],
            main_kwargs=body.get("main_kwargs") or {},
            pyver=body.get("pyver"),
            reqs=body.get("reqs"),
            stream=bool(body.get("stream", True)),
        )
        return JSONResponse(res)
    finally:
        if cleanup_fn:
            try:
                cleanup_fn()
            except Exception:
                pass

# --- 6) submit_main_file (alias pratique) ------------------------------------
@app.post("/gateway/submit-main-file")
async def submit_main_file(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Body:
      - file_path: str (un .py isolé)
      - ⬆️ Extensions:
          * file_b64: str (base64 d'un .py)
          * file_url: str (URL vers un .py)
          * code: str (contenu text → écrit dans main.py)
          * filename?: str (par défaut 'main.py' pour file_b64/file_url/code)
      - main_args?: list, main_kwargs?: dict
      - pyver?, reqs?, stream?
    """
    _require_api_key(x_api_key, authorization)
    rc = ray_client()

    filename = body.get("filename") or "main.py"
    resolved_file_path, cleanup_fn = await _resolve_file_path_from_body(
        body, path_key="file_path", default_filename=filename
    )
    if not resolved_file_path:
        raise HTTPException(400, "Missing 'file_path' (or provide 'file_b64' / 'file_url' / 'code')")

    try:
        res = rc.submit_main_file(
            file_path=resolved_file_path,
            main_args=body.get("main_args") or [],
            main_kwargs=body.get("main_kwargs") or {},
            pyver=body.get("pyver"),
            reqs=body.get("reqs"),
            stream=bool(body.get("stream", True)),
        )
        return JSONResponse(res)
    finally:
        if cleanup_fn:
            try:
                cleanup_fn()
            except Exception:
                pass

# --- 7) push_golden (construction publication d'une image golden) ------------
@app.post("/gateway/push-golden")
async def push_golden(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Body:
      - pyver: str
      - reqs?: str (ex: "numpy==2.1.1 pandas==2.2.3")
      - publish_mode?: str (ex: "explicit+sqsh", "all", "explicit", ...)
    """
    _require_api_key(x_api_key, authorization)
    rc = ray_client()
    pyver = body.get("pyver")
    if not pyver:
        raise HTTPException(400, "Missing 'pyver'")
    res = rc.push_golden(pyver=pyver, reqs=body.get("reqs") or "", publish_mode=body.get("publish_mode"))
    return JSONResponse(res)


# --- 8) cancel (annulation d'un job Ray en cours) -----------------------------
@app.post("/gateway/cancel")
async def cancel_job(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Cancel a running Ray job.

    Body:
      - job_id: str (required) - The Ray job ID (hex string from ObjectRef)
      - force: bool (optional, default=True) - Force kill with SIGKILL if SIGTERM fails
      - recursive: bool (optional, default=True) - Cancel child tasks too
    """
    _require_api_key(x_api_key, authorization)

    job_id = body.get("job_id")
    if not job_id:
        raise HTTPException(400, "Missing 'job_id'")

    force = body.get("force", True)
    recursive = body.get("recursive", True)

    rc = ray_client()
    try:
        cancelled = rc.cancel(job_id, force=force, recursive=recursive)
        return JSONResponse({
            "cancelled": cancelled,
            "job_id": job_id,
            "force": force,
            "recursive": recursive,
        })
    except Exception as e:
        print(f"[gateway/cancel] Error cancelling job {job_id}: {e}")
        return JSONResponse({
            "cancelled": False,
            "job_id": job_id,
            "error": str(e),
        }, status_code=500)


# --- 9) job_status (vérifier le statut d'un job) ------------------------------
@app.get("/gateway/job/{job_id}/status")
async def job_status(
    job_id: str,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """
    Check the status of a Ray job.
    Returns whether the job is done.
    """
    _require_api_key(x_api_key, authorization)

    rc = ray_client()
    try:
        is_done = rc.is_done(job_id)
        return JSONResponse({
            "job_id": job_id,
            "done": is_done,
        })
    except Exception as e:
        return JSONResponse({
            "job_id": job_id,
            "done": None,
            "error": str(e),
        }, status_code=500)


# ============================== RUN APP ======================================

# Pour uvicorn:  uvicorn cluster_gateway:app --host 0.0.0.0 --port 8787
