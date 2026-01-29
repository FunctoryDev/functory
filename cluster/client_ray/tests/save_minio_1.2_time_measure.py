#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# run_s3_save_test.py — test e2e de la sauvegarde d'un fichier retourné vers MinIO/S3
# Mesure:
#   - temps "save" (upload) exact côté client (monkey-patch du client)
#   - temps end-to-end de la soumission (incluant exécution + upload)
#
# Prérequis:
#   - Ray cluster accessible (même config que tes autres tests)
#   - Variables AWS_* pour MinIO (chargées depuis .env à la racine)
#   - Le bucket 'tmp' existe (créé si fallback direct S3)
#
# Remarque:
#   - On force TARGET=tmp pour obtenir s3://tmp/<tenant>/function_upload/...

import os
import sys
import json
import time
import hashlib
import tempfile
import pathlib
import urllib.request
import urllib.error

# ===================== HARDCODED BACKEND/AUTH/CLASSIFICATION =====================
# ⚠️ Remplace API_BASE et API_KEY par tes valeurs réelles
API_BASE = "http://127.0.0.1:8000"     # ex: "https://api.functory.local"
API_KEY  = "sk_test_replace_me"        # ta clé API (Bearer)

# Pour le classement dans ton arbo standard côté API:
OUTPUT_ASSET_KIND  = "job_output"      # ex: user_upload | job_input | job_output | doc | ...
OUTPUT_TARGET      = "tmp"             # "public" | "private" | "tmp" | None
OUTPUT_OWNER_ID    = "56aed02d-f96e-4abb-8268-1435c02950ab"  # logique: ex id fonction/run/utilisateur

# Ces 2 identifiants SONT DONNÉS À TITRE D’INFO SEULEMENT.
# On ne les transmet PAS: le serveur les déduit depuis l'API key.
TENANT_ID_INFO = "89658391-f3a9-45d7-b97c-9fd62e01f4d6"
USER_ID_INFO   = "56aed02d-f96e-4abb-8268-1435c02950ab"
# =================================================================================

# --- Import du client, même style que run_hardcoded.py ---
HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)
from functory_ray_client import FunctoryRayClient  # noqa: E402

# --- Charger .env à la racine du repo (pour AWS_* / MinIO notamment) ---
from dotenv import load_dotenv  # noqa: E402
env_path = pathlib.Path(".env")
load_dotenv(env_path)


# ---------- Monkey-patch pour mesurer le temps d'upload ----------
# On wrappe la méthode interne qui uploade les _sk_file retournés.
_ORIG_UPLOAD_FN = FunctoryRayClient._upload_files_in_return

def _timed_upload_files_in_return(self, obj):
    t0 = time.perf_counter()
    new_obj, uploaded = _ORIG_UPLOAD_FN(self, obj)
    dt = time.perf_counter() - t0
    # On stocke les métriques sur l'instance du client
    try:
        total_bytes = sum(int((u or {}).get("size") or 0) for u in (uploaded or []))
    except Exception:
        total_bytes = 0
    self._last_upload_metrics = {
        "count": len(uploaded or []),
        "bytes": int(total_bytes),
        "seconds": float(dt),
    }
    return new_obj, uploaded

# Applique le patch
FunctoryRayClient._upload_files_in_return = _timed_upload_files_in_return


# ---------- Configuration Ray/Functory ----------
def _build_client() -> FunctoryRayClient:
    # --- PROPAGER TENANT/USER AU WORKER POUR LA CLE S3 ---
    os.environ["SK_TENANT_ID"] = TENANT_ID_INFO
    os.environ["SK_USER_ID"]   = USER_ID_INFO

    # --- backend/API hardcodés (déjà présents chez toi) ---
    os.environ["SK_BACKEND_BASE"] = API_BASE.rstrip("/")
    os.environ["SK_API_KEY"] = API_KEY
    os.environ["SK_OUTPUT_ASSET_KIND"] = OUTPUT_ASSET_KIND
    if OUTPUT_TARGET:
        os.environ["SK_OUTPUT_TARGET_BUCKET"] = OUTPUT_TARGET  # <- cible logique "tmp" => bucket "tmp"
    if OUTPUT_OWNER_ID:
        os.environ["SK_OUTPUT_OWNER_ID"] = OUTPUT_OWNER_ID

    return FunctoryRayClient(
        ray_addr="ray://localhost:31001",
        default_pyver="3.11.11",
        default_reqs="",
        publish_after_run=False,
        publish_mode="none",
        cleanup=True,
        auto_init_ray=True,
    )


# ---------- Checks & helpers S3 ----------
def _check_env() -> None:
    """
    Vérifie les variables MinIO/S3 côté client.
    Elles peuvent servir au fallback (upload direct S3) et pour tester la presigned URL.
    """
    missing = []
    for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        if not os.environ.get(k):
            missing.append(k)
    if not (os.environ.get("AWS_ENDPOINT_URL_S3") or os.environ.get("AWS_ENDPOINT_URL")):
        missing.append("AWS_ENDPOINT_URL_S3 (ou AWS_ENDPOINT_URL)")
    if missing:
        raise SystemExit(
            "[ENV ERROR] Variables manquantes pour MinIO/S3: "
            + ", ".join(missing)
            + "\nExemple:\n"
            + "  export AWS_ACCESS_KEY_ID=your-minio-user\n"
            + "  export AWS_SECRET_ACCESS_KEY=your-secret-key\n"
            + "  export AWS_ENDPOINT_URL_S3=http://localhost:9000\n"
            + "  export AWS_REGION=us-east-1\n"
            + "  export AWS_S3_FORCE_PATH_STYLE=true\n"
            + "  export DEFAULT_BUCKET=uploads\n"
        )


def _target_bucket() -> str:
    """
    Sert uniquement au fallback S3: on choisit un bucket local par défaut.
    Avec l'API, c'est le serveur qui décide réellement (et crée si besoin).
    """
    bucket = (os.environ.get("DEFAULT_BUCKET") or "").strip()
    if not bucket:
        try:
            mappings = json.loads(os.environ.get("MAPPINGS_JSON", "{}") or "{}")
            if "public" in mappings and mappings["public"].get("bucket"):
                bucket = mappings["public"]["bucket"]
        except Exception:
            pass
    return bucket or "tmp"


def _ensure_bucket_exists(bucket: str) -> None:
    """Crée le bucket si absent (utile en fallback)."""
    try:
        import boto3
        from botocore.client import Config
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
        try:
            s3.head_bucket(Bucket=bucket)
        except Exception:
            try:
                s3.create_bucket(Bucket=bucket)
            except Exception:
                s3.create_bucket(
                    Bucket=bucket,
                    CreateBucketConfiguration={"LocationConstraint": region}
                )
    except Exception as e:
        raise SystemExit(f"[ENV ERROR] boto3 indisponible ou endpoint invalide: {e}")


# ---------- Bundle à exécuter : génère un binaire aléatoire de 100 MiB ----------
def _make_bundle_dir() -> str:
    """Crée un dossier temporaire avec un main.py qui écrit 100 MiB d'octets aléatoires, affiche des infos, puis retourne Path."""
    tmpdir = tempfile.mkdtemp(prefix="sk_s3_return_")
    main_py = pathlib.Path(tmpdir) / "main.py"
    main_py.write_text(
        "from pathlib import Path\n"
        "import os, time\n"
        "def main():\n"
        "    p = Path('artifact_100mb.bin')\n"
        "    size = 100 * 1024 * 1024  # 100 MiB\n"
        "    chunk = 1024 * 1024       # 1 MiB\n"
        "    print(f\"[GEN] creating {size//(1024*1024)} MiB file at: {p.resolve()}\")\n"
        "    t0 = time.perf_counter()\n"
        "    written = 0\n"
        "    report_step = 10 * 1024 * 1024  # 10 MiB\n"
        "    next_report = report_step\n"
        "    with p.open('wb') as f:\n"
        "        remaining = size\n"
        "        while remaining > 0:\n"
        "            n = chunk if remaining >= chunk else remaining\n"
        "            f.write(os.urandom(n))\n"
        "            remaining -= n\n"
        "            written += n\n"
        "            if written >= next_report:\n"
        "                print(f\"[GEN] wrote {written//(1024*1024)} MiB / {size//(1024*1024)} MiB\")\n"
        "                next_report += report_step\n"
        "    dt = time.perf_counter() - t0\n"
        "    print(f\"[GEN] done: {p.name} size={p.stat().st_size} bytes in {dt:.3f}s\")\n"
        "    return p\n",
        encoding="utf-8"
    )
    return tmpdir


# ---------- Téléchargement & vérification binaire ----------
def _download_via_presigned(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()

def _download_via_api(download_endpoint: str, api_base: str, api_key: str) -> bytes:
    """
    Appelle GET /files/{file_id}/download (auth) -> {url: presigned}
    puis télécharge le contenu.
    """
    req = urllib.request.Request(
        download_endpoint if download_endpoint.startswith("http")
        else f"{api_base.rstrip('/')}{download_endpoint}",
        method="GET",
        headers={
            "Authorization": f"Bearer {api_key}",
            "X-API-Key": api_key,
        }
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read().decode("utf-8")
    try:
        obj = json.loads(data)
        url = obj.get("url")
        if not url:
            raise ValueError("missing 'url' in download response")
    except Exception as e:
        raise RuntimeError(f"Bad download response: {e}")
    return _download_via_presigned(url)

def _download_bytes_from_desc(desc) -> bytes:
    t = desc.get("_type")
    if t == "file_asset":
        dl = (desc.get("download_endpoint") or "").strip()
        if not dl:
            raise AssertionError("file_asset sans download_endpoint.")
        return _download_via_api(dl, API_BASE, API_KEY)
    if t == "s3file":
        url = (desc.get("presigned_url") or "").strip()
        if not url:
            print("[WARN] s3file sans presigned_url — test GET ignoré (ok si presign désactivé).")
            return b""
        return _download_via_presigned(url)
    if "_sk_file" in desc or "_sk_file_ref" in desc:
        raise AssertionError("Retour non transformé (_sk_file/_sk_file_ref) — uploader client/API non appliqué ?")
    raise AssertionError("Descripteur inconnu.")

def _assert_download_size_sha(desc, expected_size: int | None = None, expected_sha256: str | None = None):
    blob = _download_bytes_from_desc(desc)
    if expected_size is not None and len(blob) != expected_size:
        raise AssertionError(f"Taille inattendue: got {len(blob)} bytes, expected {expected_size} bytes.")
    if expected_sha256:
        h = hashlib.sha256(blob).hexdigest()
        if h.lower() != str(expected_sha256).lower():
            raise AssertionError(f"SHA-256 mismatch: got {h}, expected {expected_sha256}.")


# ---------- Test principal ----------
def main() -> None:
    # MinIO/S3 pour fallback + test de presigned URL
    _check_env()
    bucket = _target_bucket()
    _ensure_bucket_exists(bucket)

    client = _build_client()
    bundle_dir = _make_bundle_dir()

    print(f"[TEST] Bundle: {bundle_dir}")
    print(f"[TEST] Fallback bucket (si upload direct S3): {bucket}")
    print(f"[TEST] API_BASE={API_BASE} | OUTPUT_KIND={OUTPUT_ASSET_KIND} | TARGET={OUTPUT_TARGET} | OWNER_ID={OUTPUT_OWNER_ID}")

    # Exécute main() du bundle (retournera Path('artifact_100mb.bin'))
    t0 = time.perf_counter()
    out = client.submit_main_bundle(
        bundle_dir,
        entrypoint="main.py",
        stream=False,           # passe à True si tu veux voir les events
        pyver="3.11.11",
        reqs="",                # aucune dep
    )
    t1 = time.perf_counter()
    e2e_s = t1 - t0

    print("--- RESULT (truncated) ---")
    _res = out.get("result", "")
    if _res:
        print((_res[:2000] + "… [truncated]") if len(_res) > 2000 else _res)

    print("--- LOGS ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        err = out.get("error") or "Unknown error"
        print(err)
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)

    meta = out.get("meta") or {}
    freturn = meta.get("function_return")
    uploaded = meta.get("uploaded_files") or []

    # 1) On doit retrouver un descripteur transformé (file_asset ou s3file)
    def _collect_descriptors(obj):
        found = []
        def walk(x):
            if isinstance(x, dict):
                t = x.get("_type")
                if t in ("file_asset", "s3file"):
                    found.append(x); return
                if "_sk_file" in x or "_sk_file_ref" in x:
                    found.append(x); return
                for v in x.values():
                    walk(v)
            elif isinstance(x, (list, tuple)):
                for v in x:
                    walk(v)
        walk(obj)
        return found

    descs = _collect_descriptors(freturn)
    desc = descs[0] if descs else (uploaded[0] if uploaded else None)

    if not desc:
        print("[FAIL] Aucun descripteur trouvé (file_asset/s3file) ni dans function_return ni meta.uploaded_files.")
        print("function_return:", json.dumps(freturn, indent=2, ensure_ascii=False))
        sys.exit(1)

    print("--- DESCRIPTOR ---")
    print(json.dumps(desc, indent=2, ensure_ascii=False))

    # 2) Téléchargement + vérification binaire (taille + SHA)
    try:
        _assert_download_size_sha(
            desc,
            expected_size=100 * 1024 * 1024,
            expected_sha256=desc.get("sha256")
        )
    except Exception as e:
        print("[FAIL] Téléchargement ou vérification binaire:", e)
        sys.exit(1)

    # 3) Affichage récap
    bucket_print = desc.get("bucket")
    key_print = desc.get("key")
    if bucket_print and key_print:
        print("[OK] Fichier uploadé et accessible.")
        print("      s3://{}/{}".format(bucket_print, key_print))
    else:
        print("[OK] Fichier uploadé via API (file_asset).")
        if desc.get("download_endpoint"):
            print("      download_endpoint:", desc.get("download_endpoint"))
        if desc.get("share_endpoint"):
            print("      share_endpoint:", desc.get("share_endpoint"))
    if desc.get("presigned_url"):
        print("      presigned_url:", desc.get("presigned_url"))

    # 4) Métriques de temps
    timings = (meta.get("timings") or {})
    run_code_s = float(timings.get("run_code_s", 0.0) or 0.0)

    # Mesures d'upload précis via monkey-patch
    upm = getattr(client, "_last_upload_metrics", None) or {}
    up_count = int(upm.get("count", 0))
    up_bytes = int(upm.get("bytes", 0))
    up_secs  = float(upm.get("seconds", 0.0))

    mb = up_bytes / 1_000_000.0 if up_bytes else 0.0
    mbps = (mb / up_secs) if (up_secs > 0 and mb > 0) else 0.0

    print("\n=== METRICS ===")
    print(f"End-to-end submit_s         : {e2e_s:.4f} s")
    if run_code_s:
        print(f"Worker run_code_s           : {run_code_s:.4f} s")
        print(f"Client overhead (approx)    : {max(e2e_s - run_code_s, 0.0):.4f} s")
    else:
        print("Worker run_code_s           : (indisponible)")
    print("--- Upload (save) ---")
    print(f"Upload files count          : {up_count}")
    print(f"Upload total size           : {mb:.3f} MB ({up_bytes} bytes)")
    print(f"Upload time                 : {up_secs:.4f} s")
    print(f"Upload throughput           : {mbps:.3f} MB/s")


if __name__ == "__main__":
    main()
