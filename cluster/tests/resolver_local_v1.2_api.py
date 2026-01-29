#!/usr/bin/env python3
# tests/api_resolve_tmp_duffing_pandas.py (standalone v3)
# ✅ Charge .env si présent
# ✅ Auto-détecte le proxy MinIO du Gateway (/gateway/minio-proxy) et renseigne AWS_ENDPOINT_URL_S3
# ✅ Résout tmp/... côté client (résolveur HTTP OU presign MinIO via boto3)
# ✅ Envoie un bundle simple qui lit l’URL HTTP (ou un chemin local si vraiment nécessaire)
# ✅ SSE en temps réel par défaut (--no-stream pour réponse JSON directe)
# ✅ Récupère function_return + logs complets + diagnostics

import os
import sys
import io
import json
import base64
import zipfile
import pathlib
import argparse
import textwrap
from typing import Dict, Any, Optional
from urllib.parse import urljoin, urlparse

import requests

# -----------------------------------------------------------------------------
# Helpers env / diagnostics
# -----------------------------------------------------------------------------
def _load_env() -> None:
    """Charge .env / .env.example si disponibles (best effort)."""
    try:
        from dotenv import load_dotenv, find_dotenv
        env_path = find_dotenv(".env") or find_dotenv(".env.example")
        if env_path:
            load_dotenv(env_path)
            print(f"[env] chargé: {env_path}")
        else:
            print("[env] aucun .env trouvé (ok si déjà exporté dans le shell)")
    except Exception:
        # non bloquant
        pass

def _headers(api_key: str, accept: str = "application/json") -> Dict[str, str]:
    return {
        "X-API-Key": api_key or "dev-any-nonempty-key",
        "Accept": accept,
        "Content-Type": "application/json",
    }

def _api_host_from_base(api_base: str) -> str:
    p = urlparse(api_base)
    return p.hostname or "127.0.0.1"

def _ensure_minio_endpoint_from_gateway(api_base: str, api_key: str) -> None:
    """
    Si AWS_ENDPOINT_URL_S3 est vide, tente de l'auto-renseigner depuis /gateway/minio-proxy.
    Ex: http://<API_HOST>:<listen_port>
    """
    if os.getenv("AWS_ENDPOINT_URL_S3", "").strip():
        return
    try:
        r = requests.get(f"{api_base}/gateway/minio-proxy", headers=_headers(api_key), timeout=6)
        r.raise_for_status()
        info = r.json() or {}
        if not info.get("enabled"):
            print("[auto] minio-proxy désactivé côté gateway")
            return
        port = info.get("listen_port")
        if not port:
            print("[auto] minio-proxy: port indisponible")
            return
        host = _api_host_from_base(api_base)
        endpoint = f"http://{host}:{port}"
        os.environ["AWS_ENDPOINT_URL_S3"] = endpoint
        print(f"[auto] AWS_ENDPOINT_URL_S3={endpoint}")
    except Exception as e:
        print(f"[auto] minio-proxy indisponible ({e})")

def _print_resolve_diag() -> None:
    print("[diag] SK_RESOLVER_URL           =", os.getenv("SK_RESOLVER_URL",""))
    print("[diag] SK_RESOLVER_PUBLIC_HOST  =", os.getenv("SK_RESOLVER_PUBLIC_HOST",""))
    print("[diag] SK_SHIM_API_KEY set?     =", bool(os.getenv("SK_SHIM_API_KEY","")))
    print("[diag] AWS_ENDPOINT_URL_S3      =", os.getenv("AWS_ENDPOINT_URL_S3",""))
    print("[diag] MAPPINGS_JSON set?       =", bool(os.getenv("MAPPINGS_JSON","").strip()))
    try:
        import boto3  # noqa
        print("[diag] boto3 importable?        = yes")
    except Exception:
        print("[diag] boto3 importable?        = no")

# -----------------------------------------------------------------------------
# Health check
# -----------------------------------------------------------------------------
def check_health(api_base: str, api_key: str) -> None:
    url = f"{api_base}/gateway/health"
    r = requests.get(url, headers=_headers(api_key), timeout=8)
    try:
        r.raise_for_status()
    except requests.HTTPError:
        print(f"[health] HTTP {r.status_code}: {r.text[:500]}", file=sys.stderr)
        sys.exit(2)
    print("[health]", r.json())

# -----------------------------------------------------------------------------
# Resolve côté client
# -----------------------------------------------------------------------------
def _try_resolver_http(logical_path: str) -> Optional[str]:
    """
    Résolveur HTTP (exposé par ta machine cliente).
    ENV:
      - SK_RESOLVER_URL        ex: http://localhost:8811/resolve
        OU
      - SK_RESOLVER_PUBLIC_HOST (port 8811 par défaut, ou host:port)
      - SK_SHIM_API_KEY (si requis par le résolveur)
    Réponses acceptées:
      {ok:true, url:"https://..."} | {ok:true, presigned_url:"..."} |
      {ok:true, items:[{url:"..."}]} | {resolved:"https://..."}
    """
    base = os.getenv("SK_RESOLVER_URL", "").strip()
    if not base:
        host = os.getenv("SK_RESOLVER_PUBLIC_HOST", "").strip()
        if not host:
            return None
        base = f"http://{host}/resolve" if ":" in host else f"http://{host}:8811/resolve"

    try:
        hdrs = {}
        if os.getenv("SK_SHIM_API_KEY"):
            hdrs["X-API-Key"] = os.getenv("SK_SHIM_API_KEY")
        url = base if base.endswith("/resolve") else urljoin(base.rstrip("/") + "/", "resolve")
        r = requests.get(url, headers=hdrs, params={"path": logical_path}, timeout=6)
        r.raise_for_status()
        data = r.json()
        cand = (
            data.get("url")
            or data.get("presigned_url")
            or data.get("resolved")
            or (data.get("items") or [{}])[0].get("url")
        )
        if isinstance(cand, str) and cand.startswith(("http://","https://")):
            print(f"[resolve:resolver] {logical_path} -> {cand}")
            return cand
        return None
    except Exception as e:
        print(f"[resolve:resolver] skip ({e})")
        return None

def _try_presign_minio(logical_path: str) -> Optional[str]:
    """
    Presigne via boto3 en utilisant MAPPINGS_JSON + AWS_ENDPOINT_URL_S3 (+ creds).
    Produit une URL HTTP (MinIO) utilisable par pandas côté worker.
    """
    mappings_json = os.getenv("MAPPINGS_JSON", "").strip()
    endpoint = os.getenv("AWS_ENDPOINT_URL_S3", "").strip()
    if not mappings_json or not endpoint:
        return None

    try:
        import boto3
        from botocore.config import Config as BotoConfig
    except Exception:
        print("[resolve:presign] boto3 manquant (pip install boto3)")
        return None

    try:
        mappings = json.loads(mappings_json)
        parts = logical_path.split("/", 1)
        root = parts[0]
        rest = parts[1] if len(parts) > 1 else ""
        ent = mappings.get(root) or {}
        bucket = ent.get("bucket") or os.getenv("DEFAULT_BUCKET") or root
        prefix = ent.get("prefix", "")
        key = (prefix + rest).lstrip("/")

        session = boto3.session.Session()
        s3 = session.client(
            "s3",
            endpoint_url=endpoint,
            config=BotoConfig(signature_version="s3v4"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        )
        url = s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=int(os.getenv("SK_PRESIGN_TTL", "3600")),
        )
        print(f"[resolve:presign] s3://{bucket}/{key} -> {url}")
        return url
    except Exception as e:
        print(f"[resolve:presign] fail ({e})")
        return None

def resolve_logical_path(logical_path: str) -> str:
    """Renvoie une URL HTTP si possible; sinon le chemin d'origine (dernier recours)."""
    if logical_path.startswith(("http://", "https://")):
        return logical_path

    # 1) Résolveur HTTP local
    url = _try_resolver_http(logical_path)
    if url:
        return url

    # 2) Presign MinIO
    url = _try_presign_minio(logical_path)
    if url:
        return url

    # 3) Tentative URL directe via endpoint (utile si buckets publics)
    endpoint = os.getenv("AWS_ENDPOINT_URL_S3", "").strip()
    if endpoint:
        try:
            parts = logical_path.split("/", 1)
            bucket = parts[0]
            key = parts[1] if len(parts) > 1 else ""
            direct = f"{endpoint.rstrip('/')}/{bucket}/{key}"
            hr = requests.head(direct, timeout=5)
            if hr.status_code == 200:
                print(f"[resolve:direct] {logical_path} -> {direct}")
                return direct
        except Exception:
            pass

    print(f"[resolve] WARN: fallback to logical path: {logical_path}")
    return logical_path

# -----------------------------------------------------------------------------
# Bundle builder (main.py lit l’URL / chemin fourni)
# -----------------------------------------------------------------------------
def make_demo_bundle(tmp_dir: pathlib.Path) -> pathlib.Path:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    main_py = tmp_dir / "main.py"
    main_py.write_text(textwrap.dedent("""
        import os
        from pathlib import Path

        class FilePath(os.PathLike):
            def __init__(self, value):
                if isinstance(value, FilePath):
                    self._path = value._path
                elif isinstance(value, Path):
                    self._path = value
                else:
                    self._path = Path(value)

            def __fspath__(self):
                return str(self._path)

            def __str__(self):
                return str(self._path)

            def __getattr__(self, name):
                return getattr(self._path, name)

                                       
        # main.py exécuté côté worker
        import os
        import pandas as pd

        def main(p:FilePath="tmp/89658391-f3a9-45d7-b97c-9fd62e01f4d6/user_upload/2025/09/56aed02d-f96e-4abb-8268-1435c02950ab/ca746853052b47ba89fc5b9933f0c09d/duffing.csv", n=5):
            print(f"[demo] resolved exists? {p.exists()} | absolute: {p.resolve() if p.exists() else '(pending resolver)'}")
            df = pd.read_csv(p)
            print("[demo] shape:", tuple(df.shape))
            print("[demo] head:")
            print(df.head(int(n)).to_string(index=False))
            return {"rows": int(len(df)), "cols": int(df.shape[1])}
    """).strip(), encoding="utf-8")
    return tmp_dir

def zip_dir_to_b64(dir_path: pathlib.Path) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        base = dir_path.resolve()
        for p in base.rglob("*"):
            if p.is_dir():
                continue
            z.write(p, arcname=str(p.relative_to(base)))
    return base64.b64encode(buf.getvalue()).decode("ascii")

# -----------------------------------------------------------------------------
# Submit API
# -----------------------------------------------------------------------------
def submit_non_stream(api_base: str, api_key: str, bundle_b64: str, pyver: str, pandas_ver: str, path_or_url: str, head_n: int) -> Dict[str, Any]:
    url = f"{api_base}/gateway/submit?stream=false"
    body = {
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "only_main": True,
        "main_kwargs": {"p": path_or_url, "n": head_n},
        "pyver": pyver,
        "reqs": f"pandas=={pandas_ver}",
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    r = requests.post(url, headers=_headers(api_key), data=json.dumps(body), timeout=600)
    if r.status_code in (401, 403):
        print(f"[submit] Auth error {r.status_code}: {r.text.strip()}", file=sys.stderr)
        sys.exit(3)
    r.raise_for_status()
    try:
        return r.json()
    except Exception:
        print("[submit] réponse non-JSON:", r.text[:500], file=sys.stderr)
        sys.exit(4)

def submit_stream(api_base: str, api_key: str, bundle_b64: str, pyver: str, pandas_ver: str, path_or_url: str, head_n: int) -> Dict[str, Any]:
    url = f"{api_base}/gateway/submit?stream=true"
    body = {
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "only_main": True,
        "main_kwargs": {"p": path_or_url, "n": head_n},
        "pyver": pyver,
        "reqs": f"pandas=={pandas_ver}",
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    print("[stream] connecting…")
    with requests.post(
        url,
        headers=_headers(api_key, accept="text/event-stream"),
        data=json.dumps(body),
        stream=True,
        timeout=900,
    ) as r:
        if r.status_code in (401, 403):
            print(f"[submit-stream] Auth error {r.status_code}: {r.text.strip()}", file=sys.stderr)
            sys.exit(3)
        r.raise_for_status()

        final: Optional[Dict[str, Any]] = None
        for raw in r.iter_lines(decode_unicode=True):
            if not raw:
                continue
            if raw.startswith(":"):  # heartbeat
                continue
            if not raw.startswith("data:"):
                continue
            try:
                payload = json.loads(raw[len("data:"):].strip())
            except Exception:
                continue
            typ = payload.get("type")
            data = payload.get("data", {})
            if typ == "event":
                evt = data or {}
                stage = evt.get("stage")
                kind  = evt.get("kind")
                msg   = (evt.get("msg") or "").rstrip("\n")
                what  = evt.get("what") or ""
                if kind == "log":
                    print(msg)
                else:
                    extra = f" | {what}" if what else ""
                    print(f"[{stage}]{extra} {msg}")
            elif typ == "final":
                final = data
                break

        if final is None:
            print("[stream] aucun 'final' reçu — flux interrompu", file=sys.stderr)
            sys.exit(5)
        print("[stream] terminé.")
        return final

# -----------------------------------------------------------------------------
# Pretty result
# -----------------------------------------------------------------------------
def pretty_print_result(res: Dict[str, Any]) -> int:
    ok = bool(res.get("ok"))
    result = res.get("result", "")
    logs = res.get("logs", "")
    err = res.get("error") or ""
    meta = res.get("meta") or {}
    fn_ret = meta.get("function_return")

    print("\n--- RESULT ---")
    print(result)

    if fn_ret is not None:
        print("\n--- FUNCTION RETURN ---")
        print(json.dumps(fn_ret, indent=2, ensure_ascii=False))

    print("\n--- LOGS (buffer complet) ---")
    print(logs)

    if not ok:
        print("\n--- ERROR ---")
        print(err or "Unknown error")

    rc = meta.get("returncode")
    if rc is not None:
        print(f"\n[returncode] {rc}")

    return 0 if ok else (rc if isinstance(rc, int) else 1)

# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------
def main() -> None:
    _load_env()  # charge .env AVANT de figer les defaults CLI

    # Defaults dynamiques (post .env)
    default_api_base  = os.getenv("SK_API_BASE", "http://localhost:8787").rstrip("/")
    default_api_key   = os.getenv("SK_API_KEY",  "your-api-key-here")
    default_pyver     = os.getenv("SK_DEMO_PYVER",   "3.11.11")
    default_pandas    = os.getenv("SK_DEMO_PANDAS",  "2.2.3")
    default_path      = os.getenv("SK_DEMO_PATH",    "tmp/89658391-f3a9-45d7-b97c-9fd62e01f4d6/user_upload/2025/09/56aed02d-f96e-4abb-8268-1435c02950ab/ca746853052b47ba89fc5b9933f0c09d/duffing.csv")
    default_head_n    = int(os.getenv("SK_DEMO_HEAD", "5"))

    ap = argparse.ArgumentParser(description="API resolve tmp/... + pandas (via /gateway/submit) [standalone v3]")
    ap.add_argument("--api-base", default=default_api_base, help="URL base du Gateway (ex: http://host:8787)")
    ap.add_argument("--api-key",  default=default_api_key,  help="X-API-Key si SK_REQUIRE_API_KEY=1 côté serveur")
    ap.add_argument("--pyver",    default=default_pyver,    help="Version Python côté worker")
    ap.add_argument("--pandas",   default=default_pandas,   help="Version pandas côté worker")
    ap.add_argument("--path",     default=default_path,     help="Chemin logique à résoudre (tmp/.../duffing.csv)")
    ap.add_argument("--head",     default=default_head_n,   type=int, help="n lignes à afficher")
    ap.add_argument("--no-stream", action="store_true",     help="Désactiver SSE (réponse JSON finale uniquement)")
    args = ap.parse_args()

    api_base = args.api_base.rstrip("/")
    api_key  = args.api_key

    print(f"[config] API_BASE={api_base}  API_KEY={'<set>' if api_key else '<empty>'}")
    check_health(api_base, api_key)

    # Auto-détecter un endpoint MinIO à partir du Gateway si manquant
    _ensure_minio_endpoint_from_gateway(api_base, api_key)
    _print_resolve_diag()

    # 1) Resolve côté client
    resolved = args.path
    print(f"[path] logical (sent as-is to worker): {resolved}")

    # 2) Bundle en mémoire
    tmpdir = pathlib.Path(os.path.abspath("./.tmp_api_resolve_bundle"))
    if tmpdir.exists():
        # nettoyage doux
        for p in sorted(tmpdir.rglob("*"), reverse=True):
            try:
                p.unlink()
            except IsADirectoryError:
                try:
                    p.rmdir()
                except Exception:
                    pass
            except Exception:
                pass
        try:
            tmpdir.rmdir()
        except Exception:
            pass
    tmpdir.mkdir(parents=True, exist_ok=True)
    make_demo_bundle(tmpdir)
    bundle_b64 = zip_dir_to_b64(tmpdir)
    print(f"✓ Bundle prêt (zip b64) depuis {tmpdir}")

    # 3) Submit via API
    try:
        if args.no_stream:
            res = submit_non_stream(api_base, api_key, bundle_b64, args.pyver, args.pandas, resolved, args.head)
        else:
            res = submit_stream(api_base, api_key, bundle_b64, args.pyver, args.pandas, resolved, args.head)
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.", file=sys.stderr); sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible vers {api_base}: {e}", file=sys.stderr); sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}", file=sys.stderr); sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}", file=sys.stderr); sys.exit(11)

    # 4) Affichage / RC
    code = pretty_print_result(res)
    sys.exit(code)

if __name__ == "__main__":
    main()
